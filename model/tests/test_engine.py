"""Unit tests for the reference model against docs/architecture contracts."""
import pytest

from conftest import commits
from progs.enc import (alu, alui, anchor_add, anchor_now, anchor_pair, barrier, branch, event, gpio_oe,
                 gpio_val, halt, ld8, ldi, loop, mark, mov, mov_from_isr, mov_from_osr, mov_to_osr,
                 pull, pull_osr, push, push_isr, sample, sample_take, sched, shift, shift_clear, st8,
                 time_, w, wait, waitpin)
from pemu_model import FAULT, STOPPED, System, isa, pin_edges


def fault_code(s, n=0):
    f = s.engines[n].fault
    return f.code if f else None


# ----- fetch/execute timing (isa.md) ---------------------------------------

def test_start_k_first_commit_k_plus_2_then_every_two(make):
    s = make([ldi(0, 1), ldi(1, 2), ldi(2, 3), halt()])   # START accepted at T=0
    s.run(10)
    assert commits(s) == [(2, "LDI"), (4, "LDI"), (6, "LDI"), (8, "HALT")]
    assert s.engines[0].state == STOPPED


def test_branch_takes_same_two_cycles(make):
    s = make([branch(isa.B_ALWAYS, 2), halt(), ldi(0, 7), halt()])
    s.run(8)
    assert commits(s) == [(2, "BRANCH"), (4, "LDI"), (6, "HALT")]


def test_wait_adds_exactly_imm_cycles(make):
    for n in (0, 1, 5):
        s = make([wait(n), ldi(0, 1), halt()])
        s.run(20)
        assert commits(s)[:2] == [(2 + n, "WAIT"), (4 + n, "LDI")]


def test_start_rejected_without_valid_image():
    s = System()
    s.configure_pins(0xFF)
    s.host("start", 0)
    s.step()
    assert s.host_results[-1] == ("start", 0, False)


# ----- ALU, MOV and memory -------------------------------------------------

@pytest.mark.parametrize("op,a,b,expect", [
    (isa.ADD, 0xFFFF, 2, 1), (isa.SUB, 1, 2, 0xFFFF), (isa.AND, 0xF0F0, 0xFF00, 0xF000),
    (isa.OR, 0x0F00, 0x00F0, 0x0FF0), (isa.XOR, 0xFFFF, 0x00FF, 0xFF00),
    (isa.SHL, 0x0001, 0x13, 0x0008), (isa.SHR, 0x8000, 15, 1), (isa.ANDN, 0xFFFF, 0x00F0, 0xFF0F),
    (isa.ASR, 0x8000, 3, 0xF000), (isa.ASR, 0x4000, 3, 0x0800), (isa.ROL, 0x8001, 1, 0x0003),
    (isa.ROR, 0x8001, 1, 0xC000), (isa.ROL, 0x1234, 0x10, 0x1234), (isa.SHL, 0x0001, 0, 0x0001),
])
def test_alu_ops_wrap_and_use_low_four_shift_bits(make, op, a, b, expect):
    s = make([ldi(0, a), ldi(1, b), alu(op, 0, 1), halt()])
    s.run(12)
    assert s.engines[0].regs[0] == expect
    assert s.engines[0].z == (expect == 0) and s.engines[0].lt is False


@pytest.mark.parametrize("op,a,expect", [
    (isa.BREV, 0x0001, 0x8000), (isa.BREV, 0x00F1, 0x8F00), (isa.BSWAP, 0x12AB, 0xAB12),
    (isa.POPC, 0xF00F, 8), (isa.POPC, 0x0007, 3), (isa.POPC, 0, 0),
    (isa.CLZ, 0x0001, 15), (isa.CLZ, 0x8000, 0), (isa.CLZ, 0, 16),
])
def test_single_register_alu_ops(make, op, a, expect):
    s = make([ldi(2, a), alu(op, 2, 0), halt()])
    s.run(10)
    e = s.engines[0]
    assert (e.regs[2], e.z, e.lt) == (expect, expect == 0, False)


def test_popc_bit0_is_odd_parity(make):
    # The intended use for UART parity: popc then and 1.
    s = make([ldi(0, 0b1011_0001), alu(isa.POPC, 0, 0), alui(isa.AND, 0, 1), halt()])
    s.run(12)
    assert s.engines[0].regs[0] == 0   # four set bits: even


def test_cmp_sets_flags_and_leaves_rd(make):
    s = make([ldi(0, 3), alui(isa.CMP, 0, 5), halt()])
    s.run(10)
    e = s.engines[0]
    assert (e.regs[0], e.z, e.lt) == (3, False, True)


def test_mov_modes(make):
    s = make([ldi(1, 0xABCD), mov(0, 1), mov_to_osr(1), mov_from_osr(2), mov_from_isr(3), halt()])
    s.run(20)
    assert s.engines[0].regs == [0xABCD, 0xABCD, 0xABCD, 0]


def test_ld8_st8_and_data_range_fault(make):
    s = make([ldi(0, 0x1A5), ldi(1, 60), st8(0, 1, 3), ld8(2, 1, 3), st8(0, 1, 4), halt()])
    s.run(30)
    e = s.engines[0]
    assert e.dmem[63] == 0xA5 and e.regs[2] == 0xA5
    assert fault_code(s) == isa.F_DATA_RANGE and e.fault.pc == 4


# ----- illegal encodings and PC range ----------------------------------------

@pytest.mark.parametrize("word", [
    w(21), w(31), w(isa.HALT, imm=1), w(isa.LDI, ra=1), w(isa.SHIFT),          # SHIFT needs TX or RX
    w(isa.SHIFT, opt=0x41), w(isa.TIME, rd=1), w(isa.ANCHOR, opt=3),
    w(isa.SCHED, opt=3), w(isa.PUSH, opt=5), w(isa.PULL, opt=4), w(isa.BRANCH, opt=1, imm=0x100),
    w(isa.ALU, ra=1, opt=0x40, imm=0), w(isa.WAITPIN, imm=8), w(isa.EVENT, rd=1, opt=0),
    w(isa.ALU, opt=0x10), w(isa.ALU, opt=0x20), w(isa.ALU, opt=isa.POPC, ra=1),
    w(isa.ALU, opt=isa.BREV, imm=1), w(isa.ALU, opt=0x40 | isa.CLZ),
])
def test_illegal_encodings_fault_before_side_effects(make, word):
    s = make([gpio_oe(0x01, 0x01), word, halt()])
    s.run(10)
    assert fault_code(s) == isa.F_ILLEGAL
    assert s.engines[0].fault.pc == 1 and s.engines[0].out_oe == 0


def test_fallthrough_past_last_word_faults(make):
    s = make([ldi(0, 1)])
    s.run(6)
    assert fault_code(s) == isa.F_PC_RANGE


def test_branch_outside_image_faults(make):
    s = make([branch(isa.B_ALWAYS, 9), halt()])
    s.run(6)
    assert fault_code(s) == isa.F_PC_RANGE


def test_first_fault_preserved():
    s = System()
    s.configure_pins(0xFF)
    e = s.engines[0]
    e.load([w(21)])
    s.host("start", 0)
    s.run(5)
    first = e.fault
    e._raise_fault(isa.F_DATA_RANGE, 99)
    assert e.fault is first and e.more_errors


# ----- branches and loops -----------------------------------------------------

def test_loop_runs_n_times_and_zero_falls_through(make):
    prog = [ldi(0, 3), ldi(1, 0), alui(isa.ADD, 1, 1), loop(0, 2), ldi(2, 0), loop(2, 0), halt()]
    s = make(prog)
    s.run(60)
    e = s.engines[0]
    assert e.regs[1] == 3 and e.regs[0] == 0 and e.state == STOPPED


def test_branch_on_pin_and_event(make):
    s = make([branch(isa.B_PIN1, 3, arg=5), ldi(0, 1), halt(), ldi(0, 2), halt()])
    s.run(10, pins=0x20)
    assert s.engines[0].regs[0] == 2


# ----- pins: ownership and open-drain ------------------------------------------

def test_gpio_outside_ownership_faults_without_change(make):
    s = make([gpio_oe(0x10, 0x10), halt()], own_a=0x0F)
    s.run(6)
    assert fault_code(s) == isa.F_PIN_OWNERSHIP and s.trace[-1].uio_oe == 0


def test_open_drain_never_drives_high(make):
    prog = [gpio_oe(0x03, 0x03), gpio_val(0x03, 0x01), gpio_val(0x03, 0x02), gpio_val(0x03, 0x03), halt()]
    s = make(prog, own_a=0x03, open_drain=0x03)
    for _ in range(14):
        r = s.step()
        assert r.uio_out & r.uio_oe & 0x03 == 0
    oe_history = [r.uio_oe & 3 for r in s.trace]
    assert 0b10 in oe_history and 0b01 in oe_history   # value 1 releases, value 0 drives low


def test_halt_and_fault_release_outputs(make):
    s = make([gpio_val(0x01, 0x01), gpio_oe(0x01, 0x01), halt()], own_a=0x01)
    s.run(5)
    assert s.trace[-1].uio_oe == 1
    s.run(3)
    assert s.trace[-1].uio_oe == 0


# ----- shifters and queues -------------------------------------------------------

def test_shift_tx_lsb_first_and_rx_msb_first(make):
    prog = [ldi(0, 0b10110001), mov_to_osr(0), gpio_oe(0x01, 0x01)]
    prog += [shift(tx=True, tx_pin=0)] * 8 + [halt()]
    s = make(prog, own_a=0x01)
    s.run(40)
    bits = [r.uio_out & 1 for r in s.trace if r.committed[0] == "SHIFT"]
    assert bits == [1, 0, 0, 0, 1, 1, 0, 1]

    pattern = [1, 0, 1, 1, 0, 0, 1, 0]
    s = make([shift(rx=True, msb=True, rx_pin=3)] * 8 + [mov_from_isr(0), halt()])
    i = iter(pattern)
    s.run(40, pin_fn=lambda t: (next(i, 0) << 3) if t in (2, 4, 6, 8, 10, 12, 14, 16) else 0)
    assert s.engines[0].regs[0] == 0b10110010


def test_shift_clear(make):
    s = make([ldi(0, 0xFFFF), mov_to_osr(0), shift_clear(), mov_from_osr(1), halt()])
    s.run(20)
    assert s.engines[0].regs[1] == 0


def test_pull_waits_and_push_reaches_host(make):
    s = make([pull(0), alui(isa.ADD, 0, 1), push(0), pull_osr(high=True), mov_from_osr(1), halt()])
    s.run(10)
    assert commits(s) == []           # blocked on empty TX
    s.host("tx_write", 0, data=[0x41, 0x05])
    s.run(20)
    s.host("rx_read", 0, count=1)
    s.step()
    assert s.host_results[-1] == ("rx_read", 0, [0x42])
    assert s.engines[0].regs[1] == 0x0500


def test_tx_full_cannot_accept_on_same_edge_as_engine_pop(make):
    s = make([pull(0), halt()], start=False)
    e = s.engines[0]
    s.host("tx_write", 0, data=[1, 2, 3, 4]); s.step()
    s.host("tx_write", 0, data=[5, 6, 7, 8]); s.step()
    s.host("tx_write", 0, data=[9, 10, 11, 12]); s.step()
    s.host("tx_write", 0, data=[13, 14, 15, 16]); s.step()
    assert len(e.tx) == 16
    s.host("start", 0); s.step()                 # FETCH next, PULL executes on 2nd edge
    s.step()                                     # FETCH
    s.host("tx_write", 0, data=[17])
    r = s.step()                                 # PULL pops while host pushes
    assert r.committed[0] == "PULL"
    assert s.host_results[-1] == ("tx_write", 0, False)


def test_rx_empty_cannot_satisfy_read_on_same_edge_as_push(make):
    s = make([ldi(0, 9), push(0), halt()])
    s.run(3)                                     # FETCH T=1, LDI T=2, FETCH T=3
    s.host("rx_read", 0, count=1)
    r = s.step()                                 # PUSH commits at T=4
    assert r.committed[0] == "PUSH"
    assert s.host_results[-1] == ("rx_read", 0, None)


# ----- WAITPIN ----------------------------------------------------------------

def test_waitpin_rise_ignores_already_high(make):
    s = make([waitpin(isa.W_RISE, 2), halt()])
    s.run(20, pin_fn=lambda t: 0x04 if t < 8 or t >= 12 else 0)
    assert commits(s)[0] == (12, "WAITPIN")


def test_waitpin_latch_sets_anchor_to_match_tick(make):
    s = make([waitpin(isa.W_FALL, 0, latch=True), halt()])
    s.run(20, pin_fn=lambda t: 0 if t >= 9 else 1)
    assert s.engines[0].anchor == 9


def test_waitpin_timeout_counts_observations(make):
    s = make([waitpin(isa.W_HIGH, 0), halt()], wait_limit=3)
    s.run(10, pins=0)
    assert fault_code(s) == isa.F_WAIT_TIMEOUT and s.engines[0].fault.time == 4
    s = make([waitpin(isa.W_HIGH, 0), halt()], wait_limit=3)
    s.run(10, pin_fn=lambda t: 1 if t == 4 else 0)       # match on last allowed observation wins
    assert fault_code(s) is None and commits(s)[0] == (4, "WAITPIN")


# ----- time, anchor and scheduled actions (timing.md) ------------------------------

def test_time_and_anchor_modes(make):
    s = make([time_(0), anchor_now(), anchor_add(10), ldi(2, 0x1234), ldi(3, 0x0001), anchor_pair(2), halt()],
             time=0x0001FFFE)
    s.run(20)
    e = s.engines[0]
    assert (e.regs[1] << 16 | e.regs[0]) == 0x0001FFFE + 2
    assert e.anchor == 0x00011234


def _sched_prog(offset, extra=()):
    return [gpio_val(0x01, 0x01), anchor_now(), ldi(0, 0x0100), sched(isa.S_DRIVE, 0, offset), *extra,
            barrier(), halt()]


def test_sched_minimum_lead(make):
    # ANCHOR NOW commits at T=4; SCHED commits at T=8, so lead = 4 + offset - 8
    s = make(_sched_prog(7))                    # lead 3
    s.run(30)
    assert fault_code(s) == isa.F_ACTION_LATE
    s = make(_sched_prog(8))                    # lead 4: accepted, fires exactly at due
    s.run(30)
    assert fault_code(s) is None
    assert (12, 0) in pin_edges(s.trace, 0)


def test_sched_order_and_equal_deadline_fault(make):
    for second in (20, 30):
        s = make(_sched_prog(30, extra=[sched(isa.S_DRIVE, 0, second)]))
        s.run(60)
        assert fault_code(s) == isa.F_ACTION_ORDER


def test_full_queue_blocks_then_admits(make):
    prog = [anchor_now(), ldi(0, 0x0101), ldi(1, 0x0100),
            sched(isa.S_DRIVE, 0, 20), sched(isa.S_DRIVE, 1, 30), sched(isa.S_DRIVE, 0, 40),
            barrier(), halt()]
    s = make(prog, own_a=0x01)
    s.run(80)
    assert fault_code(s) is None
    assert pin_edges(s.trace, 0)[1:] == [(32, 0), (42, 1)]
    assert [t for t, m in commits(s) if m == "SCHED"][2] == 23      # admitted the edge after the head fired


def test_horizon_and_rollover(make):
    s = make(_sched_prog(8), time=0xFFFFFFFC)   # deadline crosses 2^32
    s.run(40)
    assert fault_code(s) is None and (8, 0) in pin_edges(s.trace, 0)
    # anchor = 0x80000000, offset 100, SCHED at T=10: lead = 2^31 + 90, outside the horizon
    s = make([ldi(0, 0x0100), ldi(2, 0), ldi(3, 0x8000), anchor_pair(2), sched(isa.S_DRIVE, 0, 100), halt()])
    s.run(30)
    assert fault_code(s) == isa.F_ACTION_LATE


def test_immediate_and_scheduled_collision_faults(make):
    # SCHED commits at T=8 with offset 8 from anchor T=4 => fires at T=12;
    # WAIT 0 commits at T=10, so the following GPIO commits on T=12 as well.
    prog = [gpio_oe(0x01, 0x01), anchor_now(), ldi(0, 0x0100), sched(isa.S_DRIVE, 0, 8),
            wait(0), gpio_val(0x01, 0x01), halt()]
    s = make(prog, own_a=0x01)
    s.run(30)
    assert fault_code(s) == isa.F_ACTION_COLLISION and s.engines[0].fault.time == 12


def test_scheduled_sample_and_sample_busy(make):
    prog = [anchor_now(), ldi(0, 0x0C00), sched(isa.S_SAMPLE, 0, 20), sample_take(1), halt()]
    s = make(prog)
    s.run(40, pin_fn=lambda t: 0x08 if t == 22 else 0x04)   # anchor T=2, due T=22
    assert s.engines[0].regs[1] == 0x08 and s.engines[0].sample_tick == 22
    prog = [anchor_now(), ldi(0, 0x0100), sched(isa.S_SAMPLE, 0, 20), sched(isa.S_SAMPLE, 0, 30), halt()]
    s = make(prog)
    s.run(30)
    assert fault_code(s) == isa.F_SAMPLE_BUSY


def test_stop_cancels_pending_actions(make):
    s = make(_sched_prog(30))
    s.run(10)
    assert s.engines[0].queue
    s.host("stop", 0)
    s.step()
    assert not s.engines[0].queue and s.trace[-1].uio_oe == 0


# ----- events and markers ------------------------------------------------------

def test_simultaneous_post_and_take_leave_flag_set():
    s = System()
    s.configure_pins(0x0F, 0xF0)
    a, b = s.engines
    a.load([event(isa.E_POST, 0), event(isa.E_POST, 0), halt()])
    b.load([ldi(0, 0), event(isa.E_TAKE, 0), halt()])
    s.host("start", 0); s.host("start", 1)
    s.run(12)
    # A posts at T=2 and T=4; B's TAKE consumes the T=2 post on T=4 while A posts again
    assert s.events & 1 == 1
    assert commits(s, 1)[1] == (4, "EVENT")


def test_mark_emits_marker(make):
    s = make([mark(0x5A), halt()])
    s.run(6)
    assert s.markers == [(2, 0, 0x5A)]


def test_image_crc_check_value():
    assert isa.crc32_bytes(b"123456789") == 0xCBF43926
