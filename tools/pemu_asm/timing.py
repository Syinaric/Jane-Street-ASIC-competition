"""Cycle costs and the static scheduled-action checker (docs/architecture/timing.md).

Every instruction commits two cycles after the previous one, except WAIT n
(2 + n) and instructions that wait on an input, a queue or a flag.

The checker explores every path through the program from its entry, the way
the engine would run it, tracking exactly, relative to the current commit:
the anchor, the deadlines of queued actions, a pending SAMPLE, and register
and flag values wherever they are known (so `ldi r3, 10 ... loop r3` runs ten
times). A branch whose outcome depends on data is followed both ways. A loop
whose state repeats is covered for every later pass. Each SCHED gets one
verdict over all paths that reach it:

  OK        every path reaching it gives lead >= 4, in deadline order, without
            an uncertain wait; the smallest lead is reported
  FAIL      some path from its anchor faults for certain (ACTION_LATE,
            ACTION_ORDER or SAMPLE_BUSY) without depending on a data-dependent
            branch
  UNPROVEN  anything else: an input wait of unknown length before it, a
            data-dependent branch, an unknown anchor, or the search hit its limit

An unknown duration is never treated as zero, and OK is never given for a
path the checker could not follow.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .assembler import Image, load_manifest

BLOCKING = {"waitpin", "pull", "push", "event.take", "barrier", "sample.take"}
MAX_STATES = 200_000          # search limit; beyond it every open verdict is UNPROVEN
WIDEN_AFTER = 300             # visits to one place before exact values are dropped


@dataclass
class Cost:
    cycles: int            # cycles from the previous commit to this commit (fixed part)
    exact: bool            # False when the instruction can wait longer
    note: str = ""

    def __str__(self):
        return f"{self.cycles}" if self.exact else f"{self.cycles}+"


@dataclass
class Finding:
    level: str             # "ok", "fail" or "unproven"
    address: int
    line_no: int
    message: str


def cost(mnemonic: str, imm: int, per: int = 2) -> Cost:
    if mnemonic == "wait":
        return Cost(per + imm, True)
    if mnemonic.startswith("waitpin"):
        return Cost(per, False, "waits for the pin")
    if mnemonic in BLOCKING:
        return Cost(per, False, "waits for the host, queue or flag")
    if mnemonic.startswith("sched"):
        return Cost(per, False, "waits only if two actions are already queued")
    return Cost(per, True)


# ---- engine state as the checker sees it -------------------------------------

@dataclass(frozen=True)
class _State:
    pc: int
    regs: tuple            # four values, None = unknown
    z: object              # True, False or None
    lt: object
    slack: object          # anchor - now, None = unknown anchor
    exact: bool            # slack exact (False: an upper bound after an unknown wait)
    queue: tuple           # deadlines of queued actions, relative to now, ascending
    q_exact: bool          # False: some of those may already have fired
    sample: object         # "idle", "valid", a relative deadline, or None = unknown
    choice: bool           # a data-dependent branch was taken since the anchor


def _advance(s: _State, c: int, exact: bool = True) -> _State:
    """Move `now` forward by c cycles (at least c when not exact)."""
    queue = tuple(q - c for q in s.queue if q - c >= 0)
    sample = s.sample
    if isinstance(sample, int):
        sample = sample - c if sample - c >= 0 else "valid"
        if not exact and sample != "valid":
            sample = None
    return replace(s, slack=None if s.slack is None else s.slack - c,
                   exact=s.exact and exact, queue=queue,
                   q_exact=s.q_exact and (exact or not queue), sample=sample)


def _alu(name: str, a: int, b: int) -> int:
    sh = b & 15
    y = {"add": a + b, "sub": a - b, "and": a & b, "or": a | b, "xor": a ^ b, "andn": a & ~b,
         "shl": a << sh, "shr": a >> sh, "asr": (a - 0x10000 if a & 0x8000 else a) >> sh,
         "rol": (a << sh) | (a >> (16 - sh)), "ror": (a >> sh) | (a << (16 - sh)),
         "brev": int(f"{a:016b}"[::-1], 2), "bswap": (a << 8) | (a >> 8),
         "popc": bin(a).count("1"), "clz": 16 - a.bit_length()}[name]
    return y & 0xFFFF


def analyse(image: Image) -> list[Finding]:
    m = load_manifest()
    per, min_lead = m["timing"]["cycles_per_instruction"], m["timing"]["min_lead"]
    op_name = {v: k for k, v in m["opcodes"].items()}
    alu_name = {v: k for k, v in m["alu"].items() if k != "imm_select"}
    br = m["branch"]
    st, words = image.statements, image.words
    n = len(words)

    def fields(w):
        return (op_name.get(w >> 27, "ILLEGAL"), (w >> 25) & 3, (w >> 23) & 3, (w >> 16) & 0x7F,
                w & 0xFFFF)

    outcomes: dict[int, list] = {i: [] for i, s in enumerate(st) if s.mnemonic.startswith("sched")}

    def note(pc, kind, s, text, lead=None):
        outcomes[pc].append((kind, s.choice, text, lead))

    def step(s: _State) -> list[_State]:
        """Successor states after the instruction at s.pc commits (empty: the path ends)."""
        pc = s.pc
        op, rd, ra, opt, imm = fields(words[pc])
        regs = list(s.regs)
        nxt = pc + 1

        def go(state, *, pc_=None, **kw):
            return replace(state, pc=nxt if pc_ is None else pc_, regs=tuple(regs), **kw)

        if op in ("HALT", "ILLEGAL"):
            return []
        if op == "LDI":
            regs[rd] = imm
        elif op == "MOV":
            if opt & 3 == 0:
                regs[rd] = regs[ra]
            elif opt & 3 != 1:                               # from ISR or OSR: not tracked
                regs[rd] = None
        elif op == "ALU":
            name = alu_name[opt & 0xF]
            a, b = s.regs[rd], (imm if opt & 0x40 else s.regs[ra])
            if name in ("brev", "bswap", "popc", "clz"):
                b = 0
            if name == "cmp":
                known = a is not None and b is not None
                return [go(_advance(s, per), z=(a == b) if known else None,
                           lt=(a < b) if known else None)]
            y = _alu(name, a, b) if a is not None and b is not None else None
            regs[rd] = y
            return [go(_advance(s, per), z=None if y is None else y == 0, lt=False)]
        elif op in ("LD8", "TIME") or (op == "SAMPLE" and not opt & 1) or \
                (op == "EVENT" and opt & 3 == 1):
            regs[rd] = None
            if op == "TIME":
                regs[rd | 1] = None
        elif op == "WAIT":
            return [go(_advance(s, per + imm))]
        elif op == "WAITPIN":
            t = _advance(s, per, exact=False)
            if opt & 0x04:                                   # latch: anchor = this commit
                t = replace(t, slack=0, exact=True, choice=False)
            return [go(t)]
        elif op in ("PULL", "PUSH") or (op == "EVENT" and opt & 3 == 2):
            if op == "PULL" and not opt & 1:
                regs[rd] = None
            return [go(_advance(s, per, exact=False))]
        elif op == "BARRIER":
            if s.q_exact:
                c = max(per, s.queue[-1] + 1) if s.queue else per
                return [go(_advance(s, c))]
            return [go(replace(_advance(s, per, exact=False), queue=(), q_exact=True))]
        elif op == "SAMPLE":                                 # SAMPLE.TAKE
            regs[rd] = None
            if s.sample == "idle":
                return []                                    # would wait for ever
            if isinstance(s.sample, int):
                t = _advance(s, max(per, s.sample + 1))
            elif s.sample == "valid":
                t = _advance(s, per)
            else:
                t = _advance(s, per, exact=False)
            return [go(t, sample="idle")]
        elif op == "ANCHOR":
            t = _advance(s, per)
            mode = opt & 3
            if mode == 0:
                t = replace(t, slack=0, exact=True, choice=False)
            elif mode == 1 and t.slack is not None:
                t = replace(t, slack=t.slack + imm)
            elif mode != 1:
                t = replace(t, slack=None, exact=False)
            return [go(t)]
        elif op == "SCHED":
            return _sched(s, regs, rd, opt, imm)
        elif op == "BRANCH":
            cond = opt & 7
            flag = {br["z"]: s.z, br["nz"]: None if s.z is None else not s.z,
                    br["lt"]: s.lt, br["ge"]: None if s.lt is None else not s.lt}.get(cond)
            t = _advance(s, per)
            target = imm & 0xFF
            if cond == br["always"] or flag is True:
                return [go(t, pc_=target)]
            if flag is False:
                return [go(t)]
            return [go(t, pc_=target, choice=True), go(t, choice=True)]
        elif op == "LOOP":
            t = _advance(s, per)
            r = s.regs[rd]
            target = imm & 0xFF
            if r is None:
                regs[rd] = None
                return [go(t, pc_=target, choice=True), go(t, choice=True)]
            if r == 0:
                return [go(t)]
            regs[rd] = r - 1
            return [go(t, pc_=target if r - 1 else None)]
        return [go(_advance(s, per))]

    def _sched(s, regs, rd, opt, imm):
        pc = s.pc
        kind = opt & 3
        t = _advance(s, per)
        if kind == 2 and (isinstance(t.sample, int) or t.sample == "valid"):
            note(pc, "fail", s, "SAMPLE_BUSY: a scheduled sample is still pending or untaken")
            return []
        if kind == 2 and t.sample is None:
            note(pc, "unknown", s, "cannot tell whether an earlier sample was taken")
        if len(t.queue) >= 2:                                # queue full: wait for the head
            if t.q_exact:
                t = _advance(t, t.queue[-2] + 1)
            else:
                t = replace(t, exact=False)
                note(pc, "unknown", s, "the queue may be full, so the wait is unknown")
        if t.slack is None:
            note(pc, "unknown", s, "the anchor is not known on this path")
            t2 = replace(t, queue=(), q_exact=False, sample=None if kind == 2 else t.sample)
            return [replace(t2, pc=pc + 1, regs=tuple(regs))]
        lead = t.slack + imm
        if lead < min_lead:
            bound = "" if t.exact else "at most "
            note(pc, "fail", s, f"lead {bound}{lead} cycles; needs >= {min_lead}", lead)
            return []
        if t.queue:
            if t.q_exact and t.exact and lead <= t.queue[-1]:
                note(pc, "fail", s, f"deadline {lead} cycles ahead is not after the queued one "
                                    f"at {t.queue[-1]} (ACTION_ORDER)")
                return []
            if not (t.q_exact and t.exact):
                note(pc, "unknown", s, "cannot prove deadline order against actions that may still be queued")
        if not t.exact:
            note(pc, "unknown", s, f"lead at most {lead} cycles after an input wait of unknown length", lead)
        else:
            note(pc, "ok", s, "", lead)
        queue = tuple(sorted(t.queue + (lead,)))
        return [replace(t, pc=pc + 1, regs=tuple(regs), queue=queue,
                        sample=lead if kind == 2 else t.sample)]

    # ---- explore every path from the entry ----
    start = _State(pc=image.entry, regs=(None,) * 4, z=None, lt=None, slack=None, exact=False,
                   queue=(), q_exact=True, sample="idle", choice=False)
    seen, work = set(), [start]
    visits_pc: dict[int, int] = {}
    visits_shape: dict[tuple, int] = {}
    complete = True
    while work:
        s = work.pop()
        if not 0 <= s.pc < n:
            continue
        visits_pc[s.pc] = visits_pc.get(s.pc, 0) + 1
        if visits_pc[s.pc] > WIDEN_AFTER and any(r is not None for r in s.regs):
            s = replace(s, regs=(None,) * 4, z=None, lt=None)
        shape = (s.pc, s.regs, s.z, s.lt)
        visits_shape[shape] = visits_shape.get(shape, 0) + 1
        if visits_shape[shape] > WIDEN_AFTER and (s.slack is not None or s.queue or s.q_exact):
            s = replace(s, slack=None, exact=False, queue=(), q_exact=False, sample=None)
        if s in seen:
            continue
        if len(seen) >= MAX_STATES:
            complete = False
            break
        seen.add(s)
        work.extend(step(s))

    # ---- one verdict per SCHED ----
    findings = []
    for pc, oc in outcomes.items():
        s = st[pc]
        where = f"{s.mnemonic} at {pc} (line {s.line_no})"
        fails = [o for o in oc if o[0] == "fail" and not o[1]]
        maybe = [o for o in oc if o[0] == "unknown" or (o[0] == "fail" and o[1])]
        leads = [o[3] for o in oc if o[0] == "ok"]
        if fails:
            text = fails[0][2]
            if fails[0][3] is not None and "at most" not in text:
                text += f". Increase the offset by {min_lead - fails[0][3]} or move work before the anchor"
            findings.append(Finding("fail", pc, s.line_no, f"{where}: {text}"))
        elif maybe or not oc or not complete:
            if maybe:
                o = maybe[0]
                why = o[2] + (" (only on a path through a data-dependent branch)" if o[0] == "fail" else "")
            elif not oc:
                why = "not reached on any path the checker could follow"
            else:
                why = f"the search stopped at {MAX_STATES} states"
            findings.append(Finding("unproven", pc, s.line_no, f"{where}: {why}"))
        else:
            findings.append(Finding("ok", pc, s.line_no,
                f"{where}: lead >= {min(leads)} cycles (>= {min_lead}) and in deadline order on every path"))
    return findings


def listing(image: Image, clock_hz: float = 40e6) -> str:
    per = load_manifest()["timing"]["cycles_per_instruction"]
    ns = 1e9 / clock_hz
    lines = [f"; clock {clock_hz / 1e6:g} MHz, {ns:g} ns per cycle; '+' = may wait longer",
             f"; {len(image.words)} words, CRC32 0x{image.crc32:08X}, entry {image.entry}",
             "; addr  word      cycles  source"]
    for s, w in zip(image.statements, image.words):
        c = cost(s.mnemonic, w & 0xFFFF, per)
        lines.append(f"  {s.address:3d}   {w:08X}  {str(c):>6}  {s.text.strip()}")
    return "\n".join(lines)


def report(findings: list[Finding]) -> str:
    if not findings:
        return "timing: no scheduled actions to check"
    tag = {"ok": "OK      ", "fail": "FAIL    ", "unproven": "UNPROVEN"}
    return "\n".join(f"timing {tag[f.level]} {f.message}" for f in findings)
