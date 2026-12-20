"""Minimal field packer for building test programs.

This is a test helper, not the project assembler: it only places fields at the
bit positions in isa.md so tests can express programs readably.
"""
from pemu_model import isa


def w(op, rd=0, ra=0, opt=0, imm=0):
    return (op << 27) | (rd << 25) | (ra << 23) | (opt << 16) | (imm & 0xFFFF)


def halt(): return w(isa.HALT)
def ldi(rd, imm): return w(isa.LDI, rd=rd, imm=imm)
def mov(rd, ra): return w(isa.MOV, rd=rd, ra=ra, opt=0)
def mov_to_osr(ra): return w(isa.MOV, ra=ra, opt=1)
def mov_from_isr(rd): return w(isa.MOV, rd=rd, opt=2)
def mov_from_osr(rd): return w(isa.MOV, rd=rd, opt=3)
def alu(op, rd, ra): return w(isa.ALU, rd=rd, ra=ra, opt=op)
def alui(op, rd, imm): return w(isa.ALU, rd=rd, opt=0x40 | op, imm=imm)
def ld8(rd, ra, imm): return w(isa.LD8, rd=rd, ra=ra, imm=imm)
def st8(rd, ra, imm): return w(isa.ST8, rd=rd, ra=ra, imm=imm)
def gpio_val(mask, val): return w(isa.GPIO, opt=0, imm=(mask << 8) | val)
def gpio_oe(mask, val): return w(isa.GPIO, opt=1, imm=(mask << 8) | val)
def sample(rd, mask): return w(isa.SAMPLE, rd=rd, imm=mask)
def sample_take(rd): return w(isa.SAMPLE, rd=rd, opt=1)


def shift(tx=False, rx=False, msb=False, tx_pin=0, rx_pin=0):
    return w(isa.SHIFT, opt=(1 if tx else 0) | (2 if rx else 0) | (4 if msb else 0),
             imm=tx_pin | (rx_pin << 3))


def shift_clear(): return w(isa.SHIFT, opt=0x40)
def branch(cond, target, arg=0): return w(isa.BRANCH, opt=cond, imm=(arg << 8) | target)
def loop(rd, target): return w(isa.LOOP, rd=rd, imm=target)
def pull(rd): return w(isa.PULL, rd=rd)
def pull_osr(high=False): return w(isa.PULL, opt=1 | (4 if high else 0))
def push(rd): return w(isa.PUSH, rd=rd)
def push_isr(): return w(isa.PUSH, opt=1)
def wait(n): return w(isa.WAIT, imm=n)
def waitpin(cond, pin, latch=False): return w(isa.WAITPIN, opt=cond | (4 if latch else 0), imm=pin)
def time_(rd): return w(isa.TIME, rd=rd)
def anchor_now(): return w(isa.ANCHOR, opt=isa.A_NOW)
def anchor_add(imm): return w(isa.ANCHOR, opt=isa.A_ADD_IMM, imm=imm)
def anchor_pair(rd): return w(isa.ANCHOR, rd=rd, opt=isa.A_FROM_PAIR)
def sched(kind, rd, offset): return w(isa.SCHED, rd=rd, opt=kind, imm=offset)
def event(mode, flag, rd=0): return w(isa.EVENT, rd=rd, opt=mode, imm=flag)
def barrier(): return w(isa.BARRIER)
def mark(tag): return w(isa.MARK, imm=tag)
