"""Assembler for the protocol-emulator engines (execution contract v0.1).

Source format, one statement per line:

    label:                        ; labels end with a colon
        mnemonic operand, operand ; comments start with ';' or '#'
    .equ NAME, expression         ; named constant
    .entry label                  ; entry point (default: first word)
    .config own=0x0F, open_drain=0x03, wait_limit=1000

Every encoding constant comes from tools/isa/encoding.toml. Every rule in
docs/architecture/isa.md is checked before a word is emitted, so an image
that assembles is an image the engine will not reject as ILLEGAL.
"""
from __future__ import annotations

import ast
import re
import tomllib
import zlib
from dataclasses import dataclass, field
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "isa" / "encoding.toml"
UNARY_ALU = ("brev", "bswap", "popc", "clz")   # ALU operations on rD alone
SHIFT_ALU = ("shl", "shr", "asr", "rol", "ror")  # immediate must be 0..15


class AsmError(Exception):
    def __init__(self, line_no: int, text: str, message: str):
        super().__init__(f"line {line_no}: {message}\n    {text.strip()}")
        self.line_no, self.message = line_no, message


@dataclass
class Statement:
    line_no: int
    text: str
    mnemonic: str
    operands: list[str]
    address: int


@dataclass
class Image:
    words: list[int]
    entry: int
    config: dict[str, int]
    statements: list[Statement]
    labels: dict[str, int]
    max_words: int

    @property
    def crc32(self) -> int:
        """Image CRC from memory.md: reflected 0xEDB88320, init and final XOR
        0xFFFFFFFF, each word's bytes low byte first (zlib's CRC-32)."""
        return zlib.crc32(b"".join(w.to_bytes(4, "little") for w in self.words))


def load_manifest(path: Path = MANIFEST) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)


# ---------------------------------------------------------------------------
# expressions: integers, names, + - * // << >> | & ^ ~ and parentheses
# ---------------------------------------------------------------------------
_BINOPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
           ast.FloorDiv: lambda a, b: a // b, ast.LShift: lambda a, b: a << b,
           ast.RShift: lambda a, b: a >> b, ast.BitOr: lambda a, b: a | b,
           ast.BitAnd: lambda a, b: a & b, ast.BitXor: lambda a, b: a ^ b}


def evaluate(expr: str, names: dict[str, int]) -> int:
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.Name):
            if node.id not in names:
                raise ValueError(f"unknown name '{node.id}'")
            return names[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.Invert)):
            v = walk(node.operand)
            return -v if isinstance(node.op, ast.USub) else ~v
        raise ValueError(f"unsupported expression '{expr}'")
    try:
        return walk(ast.parse(expr.strip(), mode="eval"))
    except SyntaxError:
        raise ValueError(f"cannot parse expression '{expr}'") from None


# ---------------------------------------------------------------------------
# parsing
# ---------------------------------------------------------------------------
_LABEL = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:(.*)$")
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _split_operands(rest: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in rest:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def _strip_comment(line: str) -> str:
    for marker in (";", "#"):
        i = line.find(marker)
        if i >= 0:
            line = line[:i]
    return line.rstrip()


# ---------------------------------------------------------------------------
# assembler
# ---------------------------------------------------------------------------
class Assembler:
    def __init__(self, manifest: dict | None = None, max_words: int | None = None):
        self.m = manifest or load_manifest()
        self.max_words = max_words or self.m["limits"]["program_words"]
        f = self.m["fields"]
        self.shift = {k: v[1] for k, v in f.items()}
        self.op = {k.lower(): v for k, v in self.m["opcodes"].items()}

    # ----- public ---------------------------------------------------------
    def assemble(self, source: str) -> Image:
        stmts, labels, equs, entry_label, config = self._first_pass(source)
        names = {**equs, **labels}
        words = [self._encode(s, names) for s in stmts]
        if not words:
            raise AsmError(0, "", "program is empty")
        entry = 0
        if entry_label is not None:
            line_no, text, name = entry_label
            if name not in labels:
                raise AsmError(line_no, text, f".entry names unknown label '{name}'")
            entry = labels[name]
        cfg = {}
        for line_no, text, key, expr in config:
            cfg[key] = self._value(expr, names, line_no, text, 0, 0xFFFF, key)
        for key in ("own", "open_drain"):
            if key in cfg and cfg[key] > 0xFF:
                raise AsmError(0, "", f".config {key} must be an 8-bit pin mask")
        return Image(words, entry, cfg, stmts, labels, self.max_words)

    # ----- pass 1: labels, constants, directives --------------------------
    def _first_pass(self, source):
        stmts, labels, equs, config = [], {}, {}, []
        entry = None
        address = 0
        for line_no, raw in enumerate(source.splitlines(), start=1):
            line = _strip_comment(raw)
            m = _LABEL.match(line)
            while m:
                name = m.group(1)
                if name in labels or name in equs:
                    raise AsmError(line_no, raw, f"duplicate name '{name}'")
                labels[name] = address
                line = m.group(2)
                m = _LABEL.match(line)
            line = line.strip()
            if not line:
                continue
            head, _, rest = line.partition(" ")
            head = head.lower()
            if head == ".equ":
                parts = _split_operands(rest.replace(" ", ",", 1)) if "," not in rest else _split_operands(rest)
                if len(parts) != 2 or not _IDENT.match(parts[0]):
                    raise AsmError(line_no, raw, ".equ needs a name and a value")
                if parts[0] in equs or parts[0] in labels:
                    raise AsmError(line_no, raw, f"duplicate name '{parts[0]}'")
                try:
                    equs[parts[0]] = evaluate(parts[1], equs)
                except ValueError as e:
                    raise AsmError(line_no, raw, str(e)) from None
            elif head == ".entry":
                entry = (line_no, raw, rest.strip())
            elif head == ".config":
                for item in _split_operands(rest):
                    key, eq, expr = item.partition("=")
                    key = key.strip().lower()
                    if not eq or key not in ("own", "open_drain", "wait_limit"):
                        raise AsmError(line_no, raw, f"unknown .config item '{item}' (own, open_drain, wait_limit)")
                    config.append((line_no, raw, key, expr))
            elif head.startswith("."):
                raise AsmError(line_no, raw, f"unknown directive '{head}'")
            else:
                if address >= self.max_words:
                    raise AsmError(line_no, raw, f"program exceeds {self.max_words} words")
                stmts.append(Statement(line_no, raw, head, _split_operands(rest), address))
                address += 1
        return stmts, labels, equs, entry, config

    # ----- operand helpers -------------------------------------------------
    def _value(self, expr, names, line_no, text, lo, hi, what):
        try:
            v = evaluate(expr, names)
        except ValueError as e:
            raise AsmError(line_no, text, str(e)) from None
        if not lo <= v <= hi:
            raise AsmError(line_no, text, f"{what} {v} out of range {lo}..{hi}")
        return v

    def _reg(self, tok, s, even=False):
        t = tok.strip().lower()
        if not re.fullmatch(r"r[0-3]", t):
            raise AsmError(s.line_no, s.text, f"expected register r0..r3, got '{tok}'")
        r = int(t[1])
        if even and r % 2:
            raise AsmError(s.line_no, s.text, f"{s.mnemonic} needs an even register pair (r0 or r2)")
        return r

    def _is_reg(self, tok):
        return bool(re.fullmatch(r"[rR][0-3]", tok.strip()))

    def _count(self, s, n):
        if len(s.operands) != n:
            raise AsmError(s.line_no, s.text, f"{s.mnemonic} takes {n} operand(s), got {len(s.operands)}")

    def _target(self, tok, s, names, image_len_hint=None):
        v = self._value(tok, names, s.line_no, s.text, 0, 255, "branch target")
        return v

    def _word(self, op, rd=0, ra=0, opt=0, imm=0):
        sh = self.shift
        return ((self.op[op] << sh["opcode"]) | (rd << sh["rd"]) | (ra << sh["ra"])
                | (opt << sh["options"]) | (imm & 0xFFFF))

    # ----- pass 2: encode one statement -------------------------------------
    def _encode(self, s: Statement, names: dict[str, int]) -> int:
        m, ops, M = s.mnemonic, s.operands, self.m
        base, _, sub = m.partition(".")
        val = lambda tok, lo, hi, what: self._value(tok, names, s.line_no, s.text, lo, hi, what)  # noqa: E731
        imm16 = lambda tok, what="immediate": val(tok, -0x8000, 0xFFFF, what) & 0xFFFF  # noqa: E731
        pin = lambda tok: val(tok, 0, M["limits"]["pins"] - 1, "pin")  # noqa: E731

        def need_sub(allowed):
            if sub not in allowed:
                raise AsmError(s.line_no, s.text, f"'{m}' needs one of: " + ", ".join(f"{base}.{a}" for a in allowed))

        def no_sub():
            if sub:
                raise AsmError(s.line_no, s.text, f"unknown instruction '{m}'")

        if base in ("halt", "barrier"):
            no_sub(); self._count(s, 0)
            return self._word(base)
        if base == "ldi":
            no_sub(); self._count(s, 2)
            return self._word("ldi", rd=self._reg(ops[0], s), imm=imm16(ops[1]))
        if base == "mov":
            no_sub(); self._count(s, 2)
            a, b = ops[0].strip().lower(), ops[1].strip().lower()
            mv = M["mov"]
            if a == "osr":
                return self._word("mov", ra=self._reg(b, s), opt=mv["to_osr"])
            if b == "isr":
                return self._word("mov", rd=self._reg(a, s), opt=mv["from_isr"])
            if b == "osr":
                return self._word("mov", rd=self._reg(a, s), opt=mv["from_osr"])
            return self._word("mov", rd=self._reg(a, s), ra=self._reg(b, s), opt=mv["reg"])
        if base in M["alu"] and base != "imm_select":
            no_sub(); self._count(s, 1 if base in UNARY_ALU else 2)
            rd = self._reg(ops[0], s)
            if base in UNARY_ALU:
                return self._word("alu", rd=rd, opt=M["alu"][base])
            if self._is_reg(ops[1]):
                return self._word("alu", rd=rd, ra=self._reg(ops[1], s), opt=M["alu"][base])
            if base in SHIFT_ALU:                           # only the low four bits are used
                amount = val(ops[1], 0, 15, "shift amount")
                return self._word("alu", rd=rd, opt=M["alu"][base] | M["alu"]["imm_select"], imm=amount)
            return self._word("alu", rd=rd, opt=M["alu"][base] | M["alu"]["imm_select"], imm=imm16(ops[1]))
        if base in ("ld8", "st8"):
            no_sub(); self._count(s, 3)
            return self._word(base, rd=self._reg(ops[0], s), ra=self._reg(ops[1], s),
                              imm=val(ops[2], 0, 0xFFFF, "address offset"))
        if base == "gpio":
            need_sub(("out", "oe")); self._count(s, 2)
            mask, value = val(ops[0], 0, 0xFF, "pin mask"), val(ops[1], 0, 0xFF, "pin value")
            opt = M["option_bits"]["gpio_oe"] if sub == "oe" else 0
            return self._word("gpio", opt=opt, imm=(mask << 8) | value)
        if base == "sample":
            if sub == "take":
                self._count(s, 1)
                return self._word("sample", rd=self._reg(ops[0], s), opt=M["option_bits"]["sample_take"])
            no_sub(); self._count(s, 2)
            return self._word("sample", rd=self._reg(ops[0], s), imm=val(ops[1], 0, 0xFF, "pin mask"))
        if base == "shift":
            ob = M["option_bits"]
            if sub == "clear":
                self._count(s, 0)
                return self._word("shift", opt=ob["shift_clear"])
            no_sub()
            opt = imm = 0
            for tok in ops:
                key, eq, expr = tok.partition("=")
                key = key.strip().lower()
                if key in ("tx", "rx") and eq and opt & ob[f"shift_{key}"]:
                    raise AsmError(s.line_no, s.text, f"shift gives {key}= twice")
                if key == "tx" and eq:
                    opt |= ob["shift_tx"]; imm |= pin(expr)
                elif key == "rx" and eq:
                    opt |= ob["shift_rx"]; imm |= pin(expr) << 3
                elif key == "msb" and not eq:
                    opt |= ob["shift_msb"]
                else:
                    raise AsmError(s.line_no, s.text, f"shift operand '{tok}' (use tx=PIN, rx=PIN, msb)")
            if not opt & (ob["shift_tx"] | ob["shift_rx"]):
                raise AsmError(s.line_no, s.text, "shift needs tx=PIN, rx=PIN or both")
            return self._word("shift", opt=opt, imm=imm)
        if base == "b":
            cond = sub or "always"
            br = M["branch"]
            if cond not in br:
                raise AsmError(s.line_no, s.text, f"unknown branch condition '{m}'")
            if cond in ("pin1", "pin0"):
                self._count(s, 2)
                return self._word("branch", opt=br[cond], imm=(pin(ops[0]) << 8) | self._target(ops[1], s, names))
            if cond == "event":
                self._count(s, 2)
                flag = val(ops[0], 0, M["limits"]["event_flags"] - 1, "event flag")
                return self._word("branch", opt=br[cond], imm=(flag << 8) | self._target(ops[1], s, names))
            self._count(s, 1)
            return self._word("branch", opt=br[cond], imm=self._target(ops[0], s, names))
        if base == "loop":
            no_sub(); self._count(s, 2)
            return self._word("loop", rd=self._reg(ops[0], s), imm=self._target(ops[1], s, names))
        if base == "pull":
            no_sub(); self._count(s, 1)
            t, ob = ops[0].strip().lower(), M["option_bits"]
            if t == "osr":
                return self._word("pull", opt=ob["pull_shifter"])
            if t == "osr_hi":
                return self._word("pull", opt=ob["pull_shifter"] | ob["pull_high_byte"])
            return self._word("pull", rd=self._reg(t, s))
        if base == "push":
            no_sub(); self._count(s, 1)
            t = ops[0].strip().lower()
            if t == "isr":
                return self._word("push", opt=M["option_bits"]["push_shifter"])
            return self._word("push", rd=self._reg(t, s))
        if base == "wait":
            no_sub(); self._count(s, 1)
            return self._word("wait", imm=val(ops[0], 0, 0xFFFF, "wait cycles"))
        if base == "waitpin":
            need_sub(tuple(k for k in M["waitpin"] if k != "latch"))
            if len(ops) not in (1, 2) or (len(ops) == 2 and ops[1].strip().lower() != "latch"):
                raise AsmError(s.line_no, s.text, "waitpin takes PIN or PIN, latch")
            opt = M["waitpin"][sub] | (M["waitpin"]["latch"] if len(ops) == 2 else 0)
            return self._word("waitpin", opt=opt, imm=pin(ops[0]))
        if base == "time":
            no_sub(); self._count(s, 1)
            return self._word("time", rd=self._reg(ops[0], s, even=True))
        if base == "anchor":
            need_sub(("now", "add", "pair"))
            an = M["anchor"]
            if sub == "now":
                self._count(s, 0)
                return self._word("anchor", opt=an["now"])
            if sub == "add":
                self._count(s, 1)
                return self._word("anchor", opt=an["add"], imm=val(ops[0], 0, 0xFFFF, "anchor increment"))
            self._count(s, 1)
            return self._word("anchor", rd=self._reg(ops[0], s, even=True), opt=an["pair"])
        if base == "sched":
            need_sub(("drive", "release", "sample")); self._count(s, 2)
            return self._word("sched", rd=self._reg(ops[0], s), opt=M["sched"][sub],
                              imm=val(ops[1], 0, 0xFFFF, "schedule offset"))
        if base == "event":
            need_sub(("post", "observe", "take"))
            ev, flag_max = M["event"], M["limits"]["event_flags"] - 1
            if sub == "observe":
                self._count(s, 2)
                return self._word("event", rd=self._reg(ops[0], s), opt=ev["observe"],
                                  imm=val(ops[1], 0, flag_max, "event flag"))
            self._count(s, 1)
            return self._word("event", opt=ev[sub], imm=val(ops[0], 0, flag_max, "event flag"))
        if base == "mark":
            no_sub(); self._count(s, 1)
            return self._word("mark", imm=val(ops[0], 0, 0xFF, "marker tag"))
        raise AsmError(s.line_no, s.text, f"unknown instruction '{m}'")


def check_branch_targets(image: Image):
    """Every branch or loop target must lie inside the image (PC_RANGE otherwise)."""
    for s, w in zip(image.statements, image.words):
        base = s.mnemonic.partition(".")[0]
        if base in ("b", "loop") and (w & 0xFF) >= len(image.words):
            raise AsmError(s.line_no, s.text, f"branch target {w & 0xFF} is outside the {len(image.words)}-word image")
    if image.entry >= len(image.words):
        raise AsmError(0, "", "entry point is outside the image")


def assemble(source: str, max_words: int | None = None) -> Image:
    image = Assembler(max_words=max_words).assemble(source)
    check_branch_targets(image)
    return image
