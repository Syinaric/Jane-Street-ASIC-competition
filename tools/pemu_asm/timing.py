"""Cycle costs and the static scheduled-action checker (docs/architecture/timing.md).

Every instruction commits two cycles after the previous one, except WAIT n
(2 + n) and instructions that wait on an input or a queue. The checker proves
what it can and says so plainly when it cannot: an unknown duration is never
treated as zero.

Checks
  1. First-path lead: from each instruction that sets the anchor (ANCHOR NOW,
     WAITPIN ..., latch), follow straight-line code to each SCHED and compute
     lead = (anchor + offset) - (cycle the SCHED commits). Lead must be >= 4.
  2. Loop rate: a LOOP whose body advances the anchor by P cycles and
     schedules an action keeps up only if one pass of the body takes <= P cycles.
"""
from __future__ import annotations

from dataclasses import dataclass

from .assembler import Image, load_manifest

BLOCKING = {"waitpin", "pull", "push", "event.take", "barrier", "sample.take"}
SPLITS = {"b.z", "b.nz", "b.lt", "b.ge", "b.pin1", "b.pin0", "b.event", "loop"}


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


def analyse(image: Image) -> list[Finding]:
    m = load_manifest()
    per, min_lead = m["timing"]["cycles_per_instruction"], m["timing"]["min_lead"]
    st, words = image.statements, image.words
    findings: list[Finding] = []

    def imm(i):
        return words[i] & 0xFFFF

    def mn(i):
        return st[i].mnemonic

    # 1. first-path lead from every anchor-setting instruction
    for start, s in enumerate(st):
        sets_anchor = s.mnemonic == "anchor.now" or (
            s.mnemonic.startswith("waitpin") and len(s.operands) == 2)
        if not sets_anchor:
            continue
        t, anchor, queued, exact, pc, seen = 0, 0, 0, True, start + 1, set()
        why = ""
        while 0 <= pc < len(st) and pc not in seen and len(seen) < 512:
            seen.add(pc)
            name = mn(pc)
            c = cost(name, imm(pc), per)
            t += c.cycles
            if name.startswith("sched"):
                if queued >= 2:
                    exact, why = False, why or "two actions may already be queued"
                due = anchor + imm(pc)
                lead = due - t
                where = f"{name} at {pc} (line {st[pc].line_no})"
                if exact and lead < min_lead:
                    findings.append(Finding("fail", pc, st[pc].line_no,
                        f"{where}: lead {lead} cycles after the anchor at {start}; needs >= {min_lead}. "
                        f"Increase the offset by {min_lead - lead} or move work before the anchor."))
                elif exact:
                    findings.append(Finding("ok", pc, st[pc].line_no,
                        f"{where}: lead {lead} cycles (>= {min_lead}) on the first path from the anchor at {start}"))
                elif lead < min_lead:
                    findings.append(Finding("fail", pc, st[pc].line_no,
                        f"{where}: lead is at most {lead} cycles; needs >= {min_lead}"))
                else:
                    findings.append(Finding("unproven", pc, st[pc].line_no,
                        f"{where}: lead at most {lead} cycles, exact value not proven ({why})"))
                queued += 1
            elif not c.exact:
                exact, why = False, f"{name} at {pc} waits for an input"
                if name.startswith("waitpin") or name in ("barrier",):
                    queued = 0 if name == "barrier" else queued
            if name == "anchor.now" or (name.startswith("waitpin") and len(st[pc].operands) == 2):
                break                          # a new anchor starts its own walk
            if name == "anchor.add":
                anchor += imm(pc)
            if name in ("halt",) or name in SPLITS:
                break
            pc = (words[pc] & 0xFF) if name == "b" else pc + 1

    # 2. loop rate: body cost per pass vs anchor advance per pass
    for end, s in enumerate(st):
        if s.mnemonic != "loop":
            continue
        top = words[end] & 0xFF
        if top > end:
            continue
        body = range(top, end + 1)
        advance = sum(imm(i) for i in body if mn(i) == "anchor.add")
        has_sched = any(mn(i).startswith("sched") for i in body)
        if not advance or not has_sched:
            continue
        fixed = sum(cost(mn(i), imm(i), per).cycles for i in body)
        waits = [mn(i) for i in body if not cost(mn(i), imm(i), per).exact and not mn(i).startswith("sched")]
        where = f"loop {top}..{end} (line {st[top].line_no}-{s.line_no})"
        if fixed > advance:
            findings.append(Finding("fail", end, s.line_no,
                f"{where}: one pass takes {fixed} cycles but the anchor advances {advance}; "
                f"scheduled edges fall behind and fault ACTION_LATE"))
        elif waits:
            findings.append(Finding("unproven", end, s.line_no,
                f"{where}: fixed cost {fixed} <= anchor advance {advance}, but {', '.join(waits)} can add time"))
        else:
            findings.append(Finding("ok", end, s.line_no,
                f"{where}: one pass takes {fixed} cycles <= anchor advance {advance}; keeps up indefinitely"))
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
