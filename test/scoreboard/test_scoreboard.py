"""RTL engine vs the reference model, compared on every clock edge.

Three kinds of scenario:
  * protocols: the firmware in firmware/*.pasm, assembled by tools/pemu_asm,
    talking to the same peers the model's protocol tests use;
  * directed: each instruction family and each fault path;
  * random: constrained-random programs with random pins and host traffic,
    restarted after every fault, so long runs reach unusual states.

Run: python -m pytest -q test/scoreboard     (needs iverilog and src/fu from #2)
"""
import os
import random
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
from scoreboard import ROOT, Recorder, check, rtl_available  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
from pemu_asm.assembler import Assembler  # noqa: E402
from pemu_model import isa  # noqa: E402
from progs.enc import (alu, alui, anchor_add, anchor_now, anchor_pair, barrier, branch,  # noqa: E402
                       event, gpio_oe, gpio_val, halt, ld8, ldi, loop, mark, mov,
                       mov_from_isr, mov_from_osr, mov_to_osr, pull, pull_osr, push,
                       push_isr, sample, sample_take, sched, shift, shift_clear, st8,
                       time_, wait, waitpin)
from progs.peers import SpiTarget, i2c_waveform, uart_waveform  # noqa: E402
from progs.protocols import spi_controller, uart_tx  # noqa: E402

pytestmark = pytest.mark.skipif(not rtl_available(), reason="needs iverilog and src/fu")


def firmware(name, **equ):
    """Assemble firmware/<name>.pasm, optionally overriding .equ constants."""
    with open(os.path.join(ROOT, "firmware", f"{name}.pasm")) as f:
        src = f.read()
    for key, value in equ.items():
        lines = [f".equ {key}, {value}" if ln.startswith(f".equ {key},") else ln
                 for ln in src.splitlines()]
        src = "\n".join(lines)
    return Assembler().assemble(src)


def started(program, own=0, wait_limit=0, entry=0):
    r = Recorder(program, own=own, wait_limit=wait_limit, entry=entry)
    r.host("start", 0)
    r.step()
    return r


def run(r, cycles, pins=0xFF, pin_fn=None, tx=(), read_rx=False):
    """Step the recorder, feeding host bytes and draining RX one per edge."""
    tx = list(tx)
    for _ in range(cycles):
        if tx and len(r.engines[0].tx) < isa.FIFO_DEPTH:
            r.host("tx_write", 0, data=[tx.pop(0)])
        elif read_rx and r.engines[0].rx:
            r.host("rx_read", 0, count=1)
        r.step(pin_fn(r.time) if pin_fn else pins)


# ---------------------------------------------------------------- protocols

@pytest.mark.parametrize("period", [16, 40])
def test_uart_tx_firmware(period):
    img = firmware("uart_tx", PERIOD=period)
    r = started(img.words, own=img.config["own"])
    run(r, period * 12 * 3 + 200, tx=[0x55, 0xA3, 0x00])
    check(r, f"uart_tx period {period}")


def test_uart_tx_at_115200_baud():
    img = firmware("uart_tx")                      # PERIOD 347 at 40 MHz
    r = started(img.words, own=img.config["own"])
    run(r, 347 * 11 + 200, tx=[0x5A])
    check(r, "uart_tx 115200")


@pytest.mark.parametrize("skew", [-0.02, 0.0, 0.02])
def test_uart_rx_firmware(skew):
    period = 40
    img = firmware("uart_rx", PERIOD=period)
    peer = uart_waveform([0x55, 0xC3, 0x0F], period * (1 + skew), start=30, gap=period)
    r = started(img.words, wait_limit=img.config.get("wait_limit", 0))
    run(r, period * 12 * 3 + 200, pin_fn=lambda t: 0xFD | peer(t) << 1, read_rx=True)
    check(r, f"uart_rx skew {skew}")


def test_uart_rx_false_start_and_framing_error():
    period = 40
    img = firmware("uart_rx", PERIOD=period)
    peer = uart_waveform([0x3C, 0x5A, 0x81], period, start=30 + 3 * period, gap=2 * period,
                         bad_stop={1}, glitches=[(30, period // 4)])
    r = started(img.words)
    run(r, period * 45, pin_fn=lambda t: 0xFD | peer(t) << 1, read_rx=True)
    tags = [tag for _, _, tag in r.markers]
    assert tags == [0xF0, 0xFE], tags                # the scenario really hits both paths
    check(r, "uart_rx false start and framing error")


@pytest.mark.parametrize("mode", [0, 1, 2, 3])
@pytest.mark.parametrize("half_wait", [None, 3])
def test_spi_controller_modes(mode, half_wait):
    r = started(spi_controller(mode, half_wait), own=0x0B)
    peer = SpiTarget(r, responses=[0xC3, 0x5A], mode=mode)
    tx = [0xA5, 0x0F]
    for _ in range(2 * 8 * (14 + 2 * (half_wait or 0)) + 300):
        if tx and not r._host_ops:
            r.host("tx_write", 0, data=[tx.pop(0)])
        r.step(peer(r.time))
    check(r, f"spi mode {mode} half_wait {half_wait}")


def test_spi_mode0_firmware():
    img = firmware("spi_mode0")
    r = started(img.words, own=img.config["own"])
    peer = SpiTarget(r, responses=[0x3C, 0x81, 0x7E], mode=0)
    tx = [0x12, 0xF0, 0x99]
    for _ in range(3 * 8 * 14 + 300):
        if tx and not r._host_ops:
            r.host("tx_write", 0, data=[tx.pop(0)])
        r.step(peer(r.time))
    check(r, "spi_mode0.pasm")


@pytest.mark.parametrize("rate", [100_000, 400_000])
def test_i2c_monitor_firmware(rate):
    rng = random.Random(rate)
    events = []
    for _ in range(2):
        events.append("S")
        events += [rng.randint(0, 1) for _ in range(9)]
        events.append("P")
    pin_fn, _, end = i2c_waveform(events, rate=rate)
    img = firmware("i2c_monitor")
    r = started(img.words)
    run(r, end + 100, pin_fn=lambda t: 0xFC | pin_fn(t), read_rx=True)
    check(r, f"i2c monitor {rate}")


# ---------------------------------------------------------------- directed

DIRECTED = {
    "alu_all_ops": ([ldi(0, 0x8421), ldi(1, 5)] +
                    [x for op in range(16) if op not in isa.ALU_UNARY
                     for x in (alu(op, 0, 1), alui(op, 0, 0x0F3C))] +
                    [alu(op, 0, 0) for op in isa.ALU_UNARY] + [halt()], {}),
    "mov_and_shifters": ([ldi(0, 0xBEEF), mov_to_osr(0), shift(tx=True, rx=True, msb=True, tx_pin=1, rx_pin=2),
                          shift(tx=True, rx=True, tx_pin=1, rx_pin=3), mov_from_isr(1), mov_from_osr(2),
                          mov(3, 1), shift_clear(), mov_from_osr(0), halt()], {"own": 0x02}),
    "data_memory": ([ldi(0, 0x5A), ldi(1, 10), st8(0, 1, 3), ld8(2, 1, 3), st8(1, 1, 53), ld8(3, 1, 53),
                     halt()], {}),
    "data_range_fault": ([ldi(1, 60), ld8(0, 1, 4), halt()], {}),
    "branches_and_loop": ([ldi(0, 3), mark(1), loop(0, 1), alui(isa.CMP, 0, 0), branch(isa.B_Z, 6),
                           halt(), branch(isa.B_PIN1, 8, arg=2), halt(), branch(isa.B_PIN0, 10, arg=0),
                           halt(), ldi(1, 0), loop(1, 0), halt()], {}),
    "gpio_and_ownership": ([gpio_val(0x0F, 0x0A), gpio_oe(0x0F, 0x03), gpio_val(0x10, 0x10), halt()],
                           {"own": 0x0F}),
    "sample_now": ([sample(0, 0xF0), sample(1, 0x0F), halt()], {}),
    "time_and_anchor": ([time_(0), anchor_now(), anchor_add(100), time_(2), anchor_pair(2), halt()], {}),
    "sched_drive_release": ([ldi(0, 0x0101), ldi(1, 0x0100), anchor_now(), sched(isa.S_DRIVE, 0, 10),
                             sched(isa.S_RELEASE, 1, 20), sched(isa.S_DRIVE, 0, 30), barrier(), halt()],
                            {"own": 0x01}),
    "sched_sample": ([ldi(0, 0xF000), anchor_now(), sched(isa.S_SAMPLE, 0, 8), sample_take(1),
                      sched(isa.S_SAMPLE, 0, 30), sched(isa.S_SAMPLE, 0, 40), halt()], {}),
    "sched_late": ([ldi(0, 0x0101), anchor_now(), sched(isa.S_DRIVE, 0, 3), halt()], {"own": 0x01}),
    "sched_order": ([ldi(0, 0x0101), anchor_now(), sched(isa.S_DRIVE, 0, 20), sched(isa.S_DRIVE, 0, 20),
                     halt()], {"own": 0x01}),
    "sched_ownership": ([ldi(0, 0x0202), anchor_now(), sched(isa.S_DRIVE, 0, 20), halt()], {"own": 0x01}),
    "collision": ([ldi(0, 0x0101), anchor_now(), sched(isa.S_DRIVE, 0, 6), gpio_val(0x01, 0),
                   gpio_val(0x01, 1), gpio_val(0x01, 0), halt()], {"own": 0x01}),
    "halt_cancels_actions": ([ldi(0, 0x0101), gpio_oe(0x01, 0x01), anchor_now(), sched(isa.S_DRIVE, 0, 40),
                              halt()], {"own": 0x01}),
    # The DRIVE is due on the exact edge HALT commits: HALT wins, the pin must not change.
    "action_due_on_halt_edge": ([ldi(0, 0x0101), anchor_now(), sched(isa.S_DRIVE, 0, 6), wait(0), halt()],
                                {"own": 0x01}),
    "wait_lengths": ([wait(0), wait(1), wait(2), wait(7), halt()], {}),
    "waitpin_levels_and_latch": ([waitpin(isa.W_HIGH, 2), waitpin(isa.W_LOW, 2, latch=True),
                                  waitpin(isa.W_RISE, 2), waitpin(isa.W_FALL, 2, latch=True), halt()], {}),
    "events": ([event(isa.E_POST, 1), event(isa.E_OBSERVE, 1, rd=2), event(isa.E_TAKE, 1),
                event(isa.E_OBSERVE, 1, rd=3), branch(isa.B_EVENT, 6, arg=0), halt(),
                event(isa.E_POST, 0), branch(isa.B_EVENT, 9, arg=0), halt(), mark(9), halt()], {}),
    "fifo_paths": ([pull(0), pull_osr(), pull_osr(high=True), push(0), mov_from_osr(1), push(1), push_isr(),
                    halt()], {}),
    "illegal_word": ([ldi(0, 1), 0xF8000000, halt()], {}),
    "pc_range": ([ldi(0, 1), ldi(1, 2)], {}),
}


@pytest.mark.parametrize("name", sorted(DIRECTED))
def test_directed(name):
    prog, cfg = DIRECTED[name]
    r = started(prog, own=cfg.get("own", 0))
    toggle = lambda t: 0xFB if (t // 9) % 2 else 0xFF   # pin 2 toggles every 9 cycles
    run(r, 160, pin_fn=toggle, tx=[0x11, 0x22, 0x33])
    check(r, name)


@pytest.mark.parametrize("limit", [1, 2, 3, 4, 9])
@pytest.mark.parametrize("cond", [isa.W_LOW, isa.W_RISE, isa.W_FALL])
def test_waitpin_timeout(limit, cond):
    r = started([waitpin(cond, 0), halt()], wait_limit=limit)
    run(r, 30, pins=0xFF)                           # pin 0 stays high: LOW and FALL never match
    check(r, f"waitpin cond {cond} limit {limit}")


def test_host_stop_clear_and_restart():
    r = started([ldi(0, 0x0101), gpio_oe(0x01, 1), anchor_now(), sched(isa.S_DRIVE, 0, 50),
                 wait(100), halt()], own=0x01)
    run(r, 20)
    r.host("stop", 0); r.step()
    run(r, 5)
    r.host("start", 0); r.step()
    run(r, 8)
    check(r, "stop and restart")


def test_fault_clear_restart():
    r = started([0xF8000000])
    run(r, 6)
    r.host("clear_fault", 0); r.step()
    run(r, 2)
    r.host("start", 0); r.step()
    run(r, 6)
    check(r, "clear and restart")


# ---------------------------------------------------------------- random

def random_program(rng, n):
    def target():
        return rng.randrange(n)
    makers = [
        lambda: ldi(rng.randrange(4), rng.choice([0, 1, 2, 0x00FF, 0x0F0F, rng.getrandbits(16)])),
        lambda: alu(rng.choice([o for o in range(16) if o not in isa.ALU_UNARY]), rng.randrange(4), rng.randrange(4)),
        lambda: alui(rng.choice([o for o in range(16) if o not in isa.ALU_UNARY]), rng.randrange(4), rng.getrandbits(16)),
        lambda: alu(rng.choice(isa.ALU_UNARY), rng.randrange(4), 0),
        lambda: mov(rng.randrange(4), rng.randrange(4)),
        lambda: rng.choice([mov_to_osr(rng.randrange(4)), mov_from_isr(rng.randrange(4)), mov_from_osr(rng.randrange(4))]),
        lambda: ld8(rng.randrange(4), rng.randrange(4), rng.randrange(70)),
        lambda: st8(rng.randrange(4), rng.randrange(4), rng.randrange(70)),
        lambda: gpio_val(rng.choice([0x01, 0x03, 0x0F, 0x10, rng.getrandbits(8)]), rng.getrandbits(8)),
        lambda: gpio_oe(rng.choice([0x01, 0x03, 0x0F, rng.getrandbits(8)]), rng.getrandbits(8)),
        lambda: sample(rng.randrange(4), rng.getrandbits(8)),
        lambda: sample_take(rng.randrange(4)),
        lambda: shift(tx=rng.random() < .6, rx=rng.random() < .6, msb=rng.random() < .5,
                      tx_pin=rng.randrange(8), rx_pin=rng.randrange(8)),
        lambda: shift_clear(),
        lambda: branch(rng.randrange(8), target(), arg=rng.randrange(8)),
        lambda: loop(rng.randrange(4), target()),
        lambda: pull(rng.randrange(4)) if rng.random() < .5 else pull_osr(high=rng.random() < .5),
        lambda: push(rng.randrange(4)) if rng.random() < .5 else push_isr(),
        lambda: wait(rng.randrange(12)),
        lambda: waitpin(rng.randrange(4), rng.randrange(8), latch=rng.random() < .5),
        lambda: time_(rng.choice([0, 2])),
        lambda: rng.choice([anchor_now(), anchor_add(rng.randrange(200)), anchor_pair(rng.choice([0, 2]))]),
        lambda: sched(rng.randrange(3), rng.randrange(4), rng.randrange(60)),
        lambda: [anchor_now(), sched(rng.randrange(3), rng.randrange(4), rng.randrange(4, 120))],
        lambda: [ldi(1, 0x0101), anchor_now(), sched(isa.S_DRIVE, 1, rng.randrange(6, 40)),
                 sched(rng.randrange(3), 1, rng.randrange(6, 60)), gpio_val(0x01, rng.getrandbits(1))],
        lambda: event(rng.randrange(3), rng.randrange(2), rd=rng.randrange(4)),
        lambda: [event(isa.E_POST, rng.randrange(2)), event(rng.randrange(3), rng.randrange(2), rd=rng.randrange(4))],
        lambda: barrier(),
        lambda: mark(rng.getrandbits(8)),
        lambda: rng.getrandbits(32),                # mostly illegal words
        lambda: halt(),
    ]
    weights = [6, 5, 5, 2, 2, 2, 2, 3, 4, 3, 2, 2, 4, 1, 4, 3, 3, 2, 3, 3, 1, 3,
               2, 3, 2, 2, 2, 1, 1, 0.3, 0.5]
    assert len(weights) == len(makers)
    prog = []
    while len(prog) < n:
        made = rng.choices(makers, weights)[0]()
        prog += [x & 0xFFFFFFFF for x in (made if isinstance(made, list) else [made])]
    return prog[:max(n, 2)]


@pytest.mark.parametrize("seed", range(100))
def test_random_programs(seed):
    rng = random.Random(seed)
    prog = random_program(rng, rng.randrange(6, 40))
    r = Recorder(prog, own=rng.choice([0x0F, 0xFF, 0x33, 0x01]),
                 wait_limit=rng.choice([0, 0, 1, 2, 3, 5, 25]))
    pins = rng.getrandbits(8)
    idle = 0
    for _ in range(2000):
        e = r.engines[0]
        if not e.running:
            idle += 1
        if idle >= 3:                               # restart after a halt or fault
            r.host("clear_fault" if e.state == "FAULT" else "start", 0)
            idle = 0
        elif rng.random() < 0.004:
            r.host("stop", 0)
        elif rng.random() < 0.08 and len(e.tx) < isa.FIFO_DEPTH:
            r.host("tx_write", 0, data=[rng.getrandbits(8)])
        elif rng.random() < 0.08 and e.rx:
            r.host("rx_read", 0, count=1)
        for b in range(8):
            if rng.random() < 0.06:
                pins ^= 1 << b
        r.step(pins)
    check(r, f"random seed {seed}")


def test_halt_edge_scenario_is_exact():
    """Guard for the directed case above: the action really is due on the HALT edge."""
    prog, cfg = DIRECTED["action_due_on_halt_edge"]
    r = started(prog, own=cfg["own"])
    run(r, 20)
    halt_edge = next(rec.time for rec in r.trace if rec.committed[0] == "HALT")
    anchor_edge = next(rec.time for rec in r.trace if rec.committed[0] == "ANCHOR")
    assert anchor_edge + 6 == halt_edge and r.engines[0].out_val == 0
