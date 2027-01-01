"""The static timing checker against the reference model.

Soundness is the point: OK must never be given to a SCHED that can fault, and
FAIL must only be given when the model really faults there. The five programs
from review each broke the earlier first-path checker; random programs then
check both properties at scale.
"""
import os
import random
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "..", "model"))
from pemu_asm import analyse, assemble  # noqa: E402
from pemu_model import System, isa  # noqa: E402

TIMING_FAULTS = {isa.F_ACTION_LATE, isa.F_ACTION_ORDER, isa.F_SAMPLE_BUSY}


def run_model(words, own=0xFF, cycles=3000, pins=None, tx=(), visited=None):
    """Run on the model; return the pcs of timing faults raised (restarting after each).

    `visited`, if given, collects the pc of every instruction the engine executed.
    """
    s = System()
    s.configure_pins(own, 0, 0)
    s.engines[0].load(words)
    s.host("start", 0)
    rng = random.Random(len(words))
    tx, faults = list(tx), []
    for k in range(cycles):
        e = s.engines[0]
        if visited is not None and e.state == "EXEC":
            visited.add(e.pc)
        if e.fault is not None:
            if e.fault.code in TIMING_FAULTS:
                faults.append(e.fault.pc)
            e.clear_fault()
            s.host("start", 0)
        elif tx and not s._host_ops and len(e.tx) < isa.FIFO_DEPTH:
            s.host("tx_write", 0, data=[tx.pop(0)])
        elif e.rx and not s._host_ops:
            s.host("rx_read", 0, count=1)
        s.step(pins(k) if pins else rng.getrandbits(8))
    return faults


def verdicts(src):
    img = assemble(src)
    return img, {f.address: f.level for f in analyse(img)}


# ---- the review cases ---------------------------------------------------------

REVIEW = {
    "nested_loops": ("""
        ldi r0, 0x0101
        ldi r2, 3
        anchor.now
outer:  ldi r3, 2
inner:  sched.drive r0, 10
        anchor.add 10
        loop r3, inner
        wait 30
        loop r2, outer
        halt""", {4: "fail"}),
    "loop_closed_with_b_nz": ("""
        ldi r0, 0x0101
        ldi r3, 5
        anchor.now
bit:    sched.drive r0, 8
        anchor.add 6
        sub r3, 1
        b.nz bit
        halt""", {3: "fail"}),
    "out_of_order_deadlines": ("""
        ldi r0, 0x0101
        anchor.now
        sched.drive r0, 40
        sched.drive r0, 20
        halt""", {2: "ok", 3: "fail"}),
    "sched_after_loop": ("""
        ldi r0, 0x0101
        ldi r3, 4
        anchor.now
spin:   loop r3, spin
        sched.drive r0, 6
        halt""", {4: "fail"}),
    "branch_skips_code_in_loop": ("""
        ldi r0, 0x0101
        ldi r3, 6
        ldi r1, 0
        anchor.now
bit:    sched.drive r0, 10
        anchor.add 12
        cmp r1, 0
        b.z skip
        wait 20
skip:   loop r3, bit
        halt""", {4: "ok"}),
}


@pytest.mark.parametrize("name", sorted(REVIEW))
def test_review_cases_match_the_model(name):
    src, expected = REVIEW[name]
    img, got = verdicts(src)
    assert got == expected
    faults = run_model(img.words, cycles=600)
    assert sorted(set(faults)) == sorted(pc for pc, v in expected.items() if v == "fail")


def test_data_dependent_branch_is_unproven_not_ok():
    # Same loop as above, but whether the slow path runs depends on a pin.
    src = """
        ldi r0, 0x0101
        ldi r3, 6
        anchor.now
bit:    sched.drive r0, 10
        anchor.add 12
        b.pin1 2, skip
        wait 20
skip:   loop r3, bit
        halt"""
    _, got = verdicts(src)
    assert got == {3: "unproven"}


def test_unknown_loop_count_keeps_up_is_ok():
    # The count comes from the host, but every pass keeps the lead: OK for any count.
    src = """
        ldi r0, 0x0101
        pull r3
        anchor.now
bit:    sched.drive r0, 10
        anchor.add 16
        loop r3, bit
        halt"""
    _, got = verdicts(src)
    assert got == {3: "ok"}


def test_every_sched_gets_a_verdict():
    src = """
        ldi r0, 0x0101
        b over
        sched.drive r0, 50
over:   halt"""
    _, got = verdicts(src)
    assert got == {2: "unproven"}                     # unreachable, still reported


# ---- random programs: soundness at scale --------------------------------------

def random_source(rng, deterministic):
    n = rng.randrange(6, 18)
    lines = [f"        ldi r{r}, {rng.randrange(0, 6)}" for r in range(4)]
    lines[0] = "        ldi r0, 0x0101"
    for i in range(n):
        k = rng.random()
        label = f"L{i}:"
        if k < 0.18:
            op = f"sched.{rng.choice(['drive', 'release', 'sample'])} r0, {rng.randrange(0, 40)}"
        elif k < 0.28:
            op = "anchor.now"
        elif k < 0.38:
            op = f"anchor.add {rng.randrange(0, 30)}"
        elif k < 0.46:
            op = f"wait {rng.randrange(0, 20)}"
        elif k < 0.54:
            op = f"loop r{rng.randrange(1, 4)}, L{rng.randrange(0, i + 1)}"
        elif k < 0.62:
            op = f"{rng.choice(['b.z', 'b.nz', 'b.lt', 'b.ge'])} L{rng.randrange(0, n)}"
        elif k < 0.70:
            op = f"{rng.choice(['sub', 'add', 'cmp'])} r{rng.randrange(1, 4)}, {rng.randrange(0, 3)}"
        elif k < 0.76:
            op = "barrier"
        elif k < 0.82:
            op = "sample.take r1"
        elif k < 0.86:
            op = "halt"
        elif deterministic:
            op = f"ldi r{rng.randrange(1, 4)}, {rng.randrange(0, 5)}"
        else:
            op = rng.choice([f"b.pin1 {rng.randrange(8)}, L{rng.randrange(0, n)}",
                             f"waitpin.{rng.choice(['rise', 'fall', 'high', 'low'])} {rng.randrange(8)}, latch",
                             f"waitpin.high {rng.randrange(8)}", "pull r3", "push r1"])
        lines.append(f"{label:8s}{op}")
    lines.append("        halt")
    return "\n".join(lines)


@pytest.mark.parametrize("seed", range(150))
def test_random_deterministic_programs(seed):
    """No inputs: the model's behaviour is fixed, so verdicts must match it exactly."""
    rng = random.Random(seed)
    img, got = verdicts(random_source(rng, deterministic=True))
    visited = set()
    faults = run_model(img.words, cycles=1500, visited=visited)
    for pc, level in got.items():
        if level == "ok":
            assert pc not in faults, f"OK at {pc} but the model faults there"
        if level == "fail":
            # FAIL means: whenever execution gets there from its anchor, it faults.
            assert pc in faults or pc not in visited, f"FAIL at {pc}, but the model ran it cleanly"
    if faults:
        assert got.get(faults[0]) in ("fail", "unproven"), (faults[0], got)


@pytest.mark.parametrize("seed", range(150))
def test_random_programs_with_inputs_never_false_ok(seed):
    rng = random.Random(1000 + seed)
    img, got = verdicts(random_source(rng, deterministic=False))
    ok = {pc for pc, level in got.items() if level == "ok"}
    for trial in range(3):
        prng = random.Random(seed * 7 + trial)
        pins = [prng.getrandbits(8)]
        for _ in range(1500):
            pins.append(pins[-1] ^ (1 << prng.randrange(8)) if prng.random() < 0.1 else pins[-1])
        faults = run_model(img.words, cycles=1500, pins=lambda k: pins[k],
                           tx=[prng.randrange(0, 5) for _ in range(6)])
        assert not ok & set(faults), f"OK given to {sorted(ok & set(faults))}, model faults there"
