"""Instruction-set constants and decoding for execution contract version 0.1.

Written from docs/architecture/isa.md only. Every encoding rule there is checked
here, so an illegal word is rejected before it can have side effects.
"""
from dataclasses import dataclass

# Opcodes (isa.md table)
HALT, LDI, MOV, ALU, LD8, ST8, GPIO, SAMPLE, SHIFT, BRANCH, LOOP = range(11)
PULL, PUSH, WAIT, WAITPIN, TIME, ANCHOR, SCHED, EVENT, BARRIER, MARK = range(11, 21)
OPCODE_NAMES = [
    "HALT", "LDI", "MOV", "ALU", "LD8", "ST8", "GPIO", "SAMPLE", "SHIFT", "BRANCH", "LOOP",
    "PULL", "PUSH", "WAIT", "WAITPIN", "TIME", "ANCHOR", "SCHED", "EVENT", "BARRIER", "MARK",
]

# ALU operations (options[3:0]); same numbering as src/fu/alu.sv
ADD, SUB, CMP, AND, OR, XOR, ANDN, SHL, SHR, ASR, ROL, ROR, BREV, BSWAP, POPC, CLZ = range(16)
ALU_UNARY = (BREV, BSWAP, POPC, CLZ)   # use R[rd] only
# BRANCH conditions (options[2:0])
B_ALWAYS, B_Z, B_NZ, B_LT, B_GE, B_PIN1, B_PIN0, B_EVENT = range(8)
# WAITPIN conditions (options[1:0])
W_LOW, W_HIGH, W_RISE, W_FALL = range(4)
# ANCHOR modes (options[1:0])
A_NOW, A_ADD_IMM, A_FROM_PAIR = range(3)
# SCHED kinds (options[1:0])
S_DRIVE, S_RELEASE, S_SAMPLE = range(3)
# EVENT operations (options[1:0])
E_POST, E_OBSERVE, E_TAKE = range(3)

# Fault codes (pins-and-reset.md)
F_NONE = 0
F_ILLEGAL = 1
F_PC_RANGE = 2
F_DATA_RANGE = 3
F_PIN_OWNERSHIP = 4
F_ACTION_LATE = 5
F_ACTION_ORDER = 6
F_ACTION_COLLISION = 7
F_SAMPLE_BUSY = 8
F_WAIT_TIMEOUT = 9
F_EMERGENCY_STOP = 10
F_EXECUTION_GUARD = 11
F_INTERNAL_QUEUE = 12

DATA_BYTES = 64
FIFO_DEPTH = 16
QUEUE_DEPTH = 2
MIN_LEAD = 4
MAX_PROGRAM = 256


@dataclass(frozen=True)
class Instr:
    word: int
    op: int
    rd: int
    ra: int
    opt: int
    imm: int

    @property
    def name(self):
        return OPCODE_NAMES[self.op] if self.op < len(OPCODE_NAMES) else f"RSV{self.op}"


class IllegalInstruction(Exception):
    pass


def fields(word):
    word &= 0xFFFFFFFF
    return Instr(word, (word >> 27) & 0x1F, (word >> 25) & 0x3, (word >> 23) & 0x3,
                 (word >> 16) & 0x7F, word & 0xFFFF)


def _need(cond):
    if not cond:
        raise IllegalInstruction()


def decode(word):
    """Return the decoded instruction or raise IllegalInstruction.

    Implements "Reserved opcodes, nonzero unused fields and unsupported option
    combinations fault before side effects".
    """
    i = fields(word)
    op, rd, ra, opt, imm = i.op, i.rd, i.ra, i.opt, i.imm
    if op == HALT or op == BARRIER:
        _need(rd == 0 and ra == 0 and opt == 0 and imm == 0)
    elif op == LDI:
        _need(ra == 0 and opt == 0)
    elif op == MOV:
        mode = opt & 3
        _need(opt >> 2 == 0 and imm == 0)
        if mode == 1:
            _need(rd == 0)
        elif mode in (2, 3):
            _need(ra == 0)
    elif op == ALU:
        _need((opt >> 4) & 0x3 == 0)
        if opt & 0xF in ALU_UNARY:
            _need(ra == 0 and imm == 0 and not opt & 0x40)
        elif opt & 0x40:
            _need(ra == 0)
        else:
            _need(imm == 0)
    elif op in (LD8, ST8):
        _need(opt == 0)
    elif op == GPIO:
        _need(rd == 0 and ra == 0 and opt >> 1 == 0)
    elif op == SAMPLE:
        _need(ra == 0 and opt >> 1 == 0)
        if opt & 1:
            _need(imm == 0)
        else:
            _need(imm >> 8 == 0)
    elif op == SHIFT:
        _need(rd == 0 and ra == 0)
        if opt & 0x40:
            _need(opt == 0x40 and imm == 0)
        else:
            _need(opt >> 3 == 0 and opt & 3 != 0 and imm >> 6 == 0)
    elif op == BRANCH:
        cond = opt & 7
        _need(rd == 0 and ra == 0 and opt >> 3 == 0)
        if cond in (B_PIN1, B_PIN0):
            _need(imm >> 11 == 0)
        elif cond == B_EVENT:
            _need(imm >> 9 == 0)
        else:
            _need(imm >> 8 == 0)
    elif op == LOOP:
        _need(ra == 0 and opt == 0 and imm >> 8 == 0)
    elif op in (PULL, PUSH):
        _need(ra == 0 and imm == 0)
        allowed = 0b101 if op == PULL else 0b001
        _need(opt & ~allowed == 0)
        if opt & 1:
            _need(rd == 0)
        elif opt & 4:
            _need(False)
    elif op == WAIT:
        _need(rd == 0 and ra == 0 and opt == 0)
    elif op == WAITPIN:
        _need(rd == 0 and ra == 0 and opt >> 3 == 0 and imm >> 3 == 0)
    elif op == TIME:
        _need(rd % 2 == 0 and ra == 0 and opt == 0 and imm == 0)
    elif op == ANCHOR:
        mode = opt & 3
        _need(opt >> 2 == 0 and mode != 3 and ra == 0)
        if mode == A_NOW:
            _need(rd == 0 and imm == 0)
        elif mode == A_ADD_IMM:
            _need(rd == 0)
        else:
            _need(rd % 2 == 0 and imm == 0)
    elif op == SCHED:
        _need(opt >> 2 == 0 and opt & 3 != 3 and ra == 0)
    elif op == EVENT:
        mode = opt & 3
        _need(opt >> 2 == 0 and mode != 3 and ra == 0 and imm >> 1 == 0)
        if mode in (E_POST, E_TAKE):
            _need(rd == 0)
    elif op == MARK:
        _need(rd == 0 and ra == 0 and opt == 0 and imm >> 8 == 0)
    else:
        _need(False)  # 21..31 reserved
    return i


def image_crc32(words):
    """Image CRC32 from memory.md: reflected 0xEDB88320, init/xorout 0xFFFFFFFF,
    bytes low-first within each word, increasing address."""
    crc = 0xFFFFFFFF
    for w in words:
        for b in range(4):
            crc ^= (w >> (8 * b)) & 0xFF
            for _ in range(8):
                crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
    return crc ^ 0xFFFFFFFF


def crc32_bytes(data):
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
    return crc ^ 0xFFFFFFFF
