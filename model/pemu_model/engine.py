"""Cycle-level model of one protocol engine (execution contract version 0.1).

Timing convention (docs/architecture/timing.md): the system calls
``evaluate`` once per active clock edge k with T(k), the counter value before
that edge. Everything committed on edge k is labelled T(k).

The engine only reads its own pre-edge state plus the shared pre-edge view
passed in ``EdgeView``; writes to shared state (event flags, host-visible
queues) are returned in ``EdgeEffects`` and applied by the system after both
engines have been evaluated.
"""
from collections import deque
from dataclasses import dataclass, field

from . import isa
from .isa import IllegalInstruction

STOPPED, FETCH, EXEC, FAULT = "STOPPED", "FETCH", "EXEC", "FAULT"
MASK32 = 0xFFFFFFFF


def sdiff32(a, b):
    """Signed 32-bit a - b."""
    d = (a - b) & MASK32
    return d - (1 << 32) if d & 0x80000000 else d


@dataclass
class Action:
    due: int
    kind: int
    mask: int
    value: int


@dataclass
class EdgeView:
    time: int            # T(k), 32-bit engine view
    pins: int            # pre-edge synchronized protocol pins uio[7:0]
    events: int          # pre-edge event flags (bit0, bit1)


@dataclass
class EdgeEffects:
    event_post: int = 0
    event_take: int = 0
    marker: int | None = None
    committed: str | None = None   # mnemonic committed this edge (trace aid)


@dataclass
class FaultInfo:
    code: int
    pc: int
    word: int
    time: int
    mask: int


class Engine:
    def __init__(self, ident=0):
        self.ident = ident
        self.imem = [0] * isa.MAX_PROGRAM
        self.prog_len = 0
        self.image_valid = False
        self.entry_pc = 0
        self.own_mask = 0
        self.wait_limit = 0
        self.tx = deque()        # host -> engine (PULL)
        self.rx = deque()        # engine -> host (PUSH)
        self.reset()

    # ----- lifecycle -------------------------------------------------
    def reset(self):
        self.state = STOPPED
        self.pc = 0
        self.ir = None
        self.regs = [0, 0, 0, 0]
        self.z = False
        self.lt = False
        self.isr = 0
        self.osr = 0
        self.anchor = 0
        self.queue = []
        self.sample_pending = False
        self.sample_valid = False
        self.sample_value = 0
        self.sample_tick = 0
        self.dmem = [0] * isa.DATA_BYTES
        self.tx.clear()
        self.rx.clear()
        self.out_val = 0
        self.out_oe = 0
        self.fault = None
        self.more_errors = False
        self._exec_new = True
        self._wait_left = 0
        self._pin_last = 0
        self._unmatched = 0

    def load(self, words, entry_pc=0):
        """Model of a completed, CRC-validated LOAD_BEGIN/WRITE_IMEM/LOAD_END."""
        assert self.state in (STOPPED, FAULT)
        assert 1 <= len(words) <= isa.MAX_PROGRAM
        self.imem = list(words) + [0] * (isa.MAX_PROGRAM - len(words))
        self.prog_len = len(words)
        self.image_valid = True
        self.entry_pc = entry_pc

    def start(self):
        """START accepted on edge k: first fetch k+1, first commit k+2."""
        if self.state != STOPPED or not self.image_valid or self.entry_pc >= self.prog_len:
            return False
        self.pc = self.entry_pc
        self.state = FETCH
        return True

    def stop(self):
        """Host STOP: release outputs, cancel actions."""
        self.state = STOPPED
        self._release()

    def clear_fault(self):
        if self.state == FAULT:
            self.fault = None
            self.more_errors = False
            self.queue = []
            self.state = STOPPED

    @property
    def running(self):
        return self.state in (FETCH, EXEC)

    def _release(self):
        self.out_oe = 0
        self.queue = []
        self.sample_pending = False
        self.sample_valid = False

    def _raise_fault(self, code, time, mask=0):
        word = self.ir.word if self.ir is not None else 0
        if self.fault is None:
            self.fault = FaultInfo(code, self.pc, word, time, mask)
        else:
            self.more_errors = True
        self.state = FAULT
        self._release()

    # ----- one clock edge ---------------------------------------------
    def evaluate(self, v: EdgeView) -> EdgeEffects:
        fx = EdgeEffects()
        if self.state == FETCH:
            self.ir = isa.fields(self.imem[self.pc])
            self.state = EXEC
            self._exec_new = True
            self._fire(v, immediate_mask=0)
            return fx
        if self.state != EXEC:
            return fx

        first = self._exec_new
        self._exec_new = False
        try:
            ins = isa.decode(self.ir.word)
        except IllegalInstruction:
            self._raise_fault(isa.F_ILLEGAL, v.time)
            return fx

        # Each handler returns (done, next_pc, immediate_pin_mask, apply_fn)
        # apply_fn performs the side effects only once every check has passed.
        result = self._execute(ins, v, fx, first)
        if self.state == FAULT:
            return fx
        done, next_pc, imm_mask, apply = result

        firing = self._head_firing(v)
        if firing is not None and imm_mask & firing.mask and firing.kind != isa.S_SAMPLE and done:
            self._raise_fault(isa.F_ACTION_COLLISION, v.time, imm_mask & firing.mask)
            return fx

        if done:
            if next_pc is not None and next_pc >= self.prog_len:
                self._raise_fault(isa.F_PC_RANGE, v.time)
                return fx
            apply()
            fx.committed = ins.name
            if self.state == EXEC:  # HALT changes state inside apply
                self.pc = next_pc
                self.state = FETCH
        self._fire(v, immediate_mask=imm_mask if done else 0)
        return fx

    # ----- scheduled actions --------------------------------------------
    def _head_firing(self, v):
        if self.queue and self.queue[0].due == v.time:
            return self.queue[0]
        return None

    def _fire(self, v, immediate_mask):
        if self.state not in (FETCH, EXEC) or not self.queue:
            return
        head = self.queue[0]
        if sdiff32(v.time, head.due) > 0:
            self._raise_fault(isa.F_INTERNAL_QUEUE, v.time, head.mask)
            return
        if head.due != v.time:
            return
        self.queue.pop(0)
        if head.kind == isa.S_DRIVE:
            self.out_val = (self.out_val & ~head.mask) | (head.value & head.mask)
            self.out_oe |= head.mask
        elif head.kind == isa.S_RELEASE:
            self.out_oe &= ~head.mask
        else:
            self.sample_pending = False
            self.sample_valid = True
            self.sample_value = v.pins & head.mask
            self.sample_tick = v.time

    # ----- instruction semantics ------------------------------------------
    def _execute(self, ins, v, fx, first):
        op, rd, ra, opt, imm = ins.op, ins.rd, ins.ra, ins.opt, ins.imm
        nxt = self.pc + 1
        noop = lambda: None  # noqa: E731

        if op == isa.HALT:
            def apply():
                self.state = STOPPED
                self._release()
            return True, None, 0, apply

        if op == isa.LDI:
            return True, nxt, 0, lambda: self._set(rd, imm)

        if op == isa.MOV:
            mode = opt & 3
            if mode == 0:
                return True, nxt, 0, lambda: self._set(rd, self.regs[ra])
            if mode == 1:
                return True, nxt, 0, lambda: setattr(self, "osr", self.regs[ra])
            if mode == 2:
                return True, nxt, 0, lambda: self._set(rd, self.isr)
            return True, nxt, 0, lambda: self._set(rd, self.osr)

        if op == isa.ALU:
            a = self.regs[rd]
            b = imm if opt & 0x40 else self.regs[ra]
            alu = opt & 0xF

            def apply():
                if alu == isa.CMP:
                    self.z = a == b
                    self.lt = a < b
                    return
                y = _alu(alu, a, b)
                self.regs[rd] = y
                self.z = y == 0
                self.lt = False
            return True, nxt, 0, apply

        if op in (isa.LD8, isa.ST8):
            addr = self.regs[ra] + imm
            if addr >= isa.DATA_BYTES:
                self._raise_fault(isa.F_DATA_RANGE, v.time)
                return None
            if op == isa.LD8:
                return True, nxt, 0, lambda: self._set(rd, self.dmem[addr])
            return True, nxt, 0, lambda: self.dmem.__setitem__(addr, self.regs[rd] & 0xFF)

        if op == isa.GPIO:
            mask, val = imm >> 8, imm & 0xFF
            if mask & ~self.own_mask & 0xFF:
                self._raise_fault(isa.F_PIN_OWNERSHIP, v.time, mask & ~self.own_mask & 0xFF)
                return None

            def apply():
                if opt & 1:
                    self.out_oe = (self.out_oe & ~mask) | (val & mask)
                else:
                    self.out_val = (self.out_val & ~mask) | (val & mask)
            return True, nxt, mask, apply

        if op == isa.SAMPLE:
            if opt & 1:
                if not self.sample_valid:
                    return False, None, 0, noop

                def apply():
                    self._set(rd, self.sample_value)
                    self.sample_valid = False
                return True, nxt, 0, apply
            return True, nxt, 0, lambda: self._set(rd, v.pins & imm)

        if op == isa.SHIFT:
            if opt & 0x40:
                def clear():
                    self.isr = 0
                    self.osr = 0
                return True, nxt, 0, clear
            tx, rx, msb = opt & 1, opt & 2, opt & 4
            tx_pin, rx_pin = imm & 7, (imm >> 3) & 7
            pin_mask = (1 << tx_pin) if tx else 0
            if pin_mask & ~self.own_mask:
                self._raise_fault(isa.F_PIN_OWNERSHIP, v.time, pin_mask)
                return None
            in_bit = (v.pins >> rx_pin) & 1

            def apply():
                if tx:
                    bit = (self.osr >> 15) & 1 if msb else self.osr & 1
                    self.osr = ((self.osr << 1) if msb else (self.osr >> 1)) & 0xFFFF
                    self.out_val = (self.out_val & ~pin_mask) | (pin_mask if bit else 0)
                if rx:
                    if msb:
                        self.isr = ((self.isr << 1) | in_bit) & 0xFFFF
                    else:
                        self.isr = (self.isr >> 1) | (in_bit << 15)
            return True, nxt, pin_mask, apply

        if op == isa.BRANCH:
            cond = opt & 7
            target = imm & 0xFF
            take = {
                isa.B_ALWAYS: True, isa.B_Z: self.z, isa.B_NZ: not self.z,
                isa.B_LT: self.lt, isa.B_GE: not self.lt,
                isa.B_PIN1: bool((v.pins >> ((imm >> 8) & 7)) & 1),
                isa.B_PIN0: not (v.pins >> ((imm >> 8) & 7)) & 1,
                isa.B_EVENT: bool((v.events >> ((imm >> 8) & 1)) & 1),
            }[cond]
            return True, target if take else nxt, 0, noop

        if op == isa.LOOP:
            target = imm & 0xFF
            r = self.regs[rd]
            if r == 0:
                return True, nxt, 0, noop
            new = r - 1
            return True, target if new != 0 else nxt, 0, lambda: self._set(rd, new)

        if op == isa.PULL:
            if not self.tx:
                return False, None, 0, noop

            def apply():
                b = self.tx.popleft()
                if opt & 1:
                    self.osr = (b << 8) if opt & 4 else b
                else:
                    self._set(rd, b)
            return True, nxt, 0, apply

        if op == isa.PUSH:
            if len(self.rx) >= isa.FIFO_DEPTH:
                return False, None, 0, noop
            val = (self.isr if opt & 1 else self.regs[rd]) & 0xFF
            return True, nxt, 0, lambda: self.rx.append(val)

        if op == isa.WAIT:
            if first:
                self._wait_left = imm
            elif self._wait_left:
                self._wait_left -= 1
            return self._wait_left == 0, nxt, 0, noop

        if op == isa.WAITPIN:
            return self._waitpin(ins, v, first, nxt)

        if op == isa.TIME:
            t = v.time

            def apply():
                self.regs[rd] = t & 0xFFFF
                self.regs[rd + 1] = (t >> 16) & 0xFFFF
            return True, nxt, 0, apply

        if op == isa.ANCHOR:
            mode = opt & 3
            if mode == isa.A_NOW:
                val = v.time
            elif mode == isa.A_ADD_IMM:
                val = (self.anchor + imm) & MASK32
            else:
                val = self.regs[rd] | (self.regs[rd + 1] << 16)
            return True, nxt, 0, lambda: setattr(self, "anchor", val)

        if op == isa.SCHED:
            return self._sched(ins, v, nxt)

        if op == isa.EVENT:
            mode, flag = opt & 3, imm & 1
            bit = 1 << flag
            if mode == isa.E_POST:
                def post():
                    fx.event_post |= bit
                return True, nxt, 0, post
            if mode == isa.E_OBSERVE:
                observed = (v.events >> flag) & 1
                return True, nxt, 0, lambda: self._set(rd, observed)
            if not v.events & bit:
                return False, None, 0, noop

            def take():
                fx.event_take |= bit
            return True, nxt, 0, take

        if op == isa.BARRIER:
            return (not self.queue), nxt, 0, noop

        if op == isa.MARK:
            def mark():
                fx.marker = imm & 0xFF
            return True, nxt, 0, mark

        raise AssertionError("decode() admitted an unknown opcode")

    def _waitpin(self, ins, v, first, nxt):
        cond = ins.opt & 3
        latch = ins.opt & 4
        cur = (v.pins >> (ins.imm & 7)) & 1
        if first:
            match = (cond == isa.W_LOW and cur == 0) or (cond == isa.W_HIGH and cur == 1)
            self._unmatched = 0
        else:
            last = self._pin_last
            match = ((cond == isa.W_LOW and cur == 0) or (cond == isa.W_HIGH and cur == 1)
                     or (cond == isa.W_RISE and last == 0 and cur == 1)
                     or (cond == isa.W_FALL and last == 1 and cur == 0))
        self._pin_last = cur
        if match:
            t = v.time

            def apply():
                if latch:
                    self.anchor = t
            return True, nxt, 0, apply
        self._unmatched += 1
        if self.wait_limit and self._unmatched >= self.wait_limit:
            self._raise_fault(isa.F_WAIT_TIMEOUT, v.time)
            return None
        return False, None, 0, lambda: None

    def _sched(self, ins, v, nxt):
        kind = ins.opt & 3
        payload = self.regs[ins.rd]
        mask, value = payload >> 8, payload & 0xFF
        if kind != isa.S_SAMPLE and mask & ~self.own_mask & 0xFF:
            self._raise_fault(isa.F_PIN_OWNERSHIP, v.time, mask & ~self.own_mask & 0xFF)
            return None
        if kind == isa.S_SAMPLE and (self.sample_pending or self.sample_valid):
            self._raise_fault(isa.F_SAMPLE_BUSY, v.time)
            return None
        if len(self.queue) >= isa.QUEUE_DEPTH:
            return False, None, 0, lambda: None
        due = (self.anchor + ins.imm) & MASK32
        lead = sdiff32(due, v.time)
        if lead < isa.MIN_LEAD:
            self._raise_fault(isa.F_ACTION_LATE, v.time, mask)
            return None
        if self.queue and sdiff32(due, self.queue[-1].due) <= 0:
            self._raise_fault(isa.F_ACTION_ORDER, v.time, mask)
            return None

        def apply():
            self.queue.append(Action(due, kind, mask, value))
            if kind == isa.S_SAMPLE:
                self.sample_pending = True
        return True, nxt, 0, apply

    def _set(self, r, val):
        self.regs[r] = val & 0xFFFF


def _alu(op: int, a: int, b: int) -> int:
    """16-bit result of every ALU operation except CMP (mirrors src/fu/alu.sv)."""
    s = b & 15
    if op == isa.ADD:
        y = a + b
    elif op == isa.SUB:
        y = a - b
    elif op == isa.AND:
        y = a & b
    elif op == isa.OR:
        y = a | b
    elif op == isa.XOR:
        y = a ^ b
    elif op == isa.ANDN:
        y = a & ~b
    elif op == isa.SHL:
        y = a << s
    elif op == isa.SHR:
        y = a >> s
    elif op == isa.ASR:
        y = (a - 0x10000 if a & 0x8000 else a) >> s
    elif op == isa.ROL:
        y = (a << s) | (a >> (16 - s))
    elif op == isa.ROR:
        y = (a >> s) | (a << (16 - s))
    elif op == isa.BREV:
        y = int(f"{a:016b}"[::-1], 2)
    elif op == isa.BSWAP:
        y = (a << 8 | a >> 8)
    elif op == isa.POPC:
        y = bin(a).count("1")
    elif op == isa.CLZ:
        y = 16 - a.bit_length()
    else:
        raise ValueError(op)
    return y & 0xFFFF
