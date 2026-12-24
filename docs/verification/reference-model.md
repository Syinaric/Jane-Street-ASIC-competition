# Engine reference model

`model/pemu_model` is an independent, cycle-level Python model of the two-engine machine. It is written only from the version 0.1 contracts in [isa](../architecture/isa.md), [timing](../architecture/timing.md), [pins and reset](../architecture/pins-and-reset.md) and [memory](../architecture/memory.md). It imports no RTL or assembler code, so agreement between the model and the RTL is meaningful evidence.

## What it covers

| Area | Modelled behavior |
|---|---|
| Fetch/execute | START on edge k, first fetch k+1, first commit k+2, ordinary commits every two edges; blocking instructions re-evaluate every edge |
| Decode | All 21 opcodes; reserved opcodes, nonzero unused fields and unsupported options fault `ILLEGAL` before side effects |
| Registers/ALU | Four 16-bit registers, Z/LT flags, 16 ALU operations numbered as in `src/fu/alu.sv`, ADD/SUB wrap, shifts and rotates by low four bits, CMP leaves rd unchanged |
| Shifters | ISR/OSR, TX/RX, MSB/LSB first, clear, duplex in one edge |
| Data memory | 64 bytes, full unsigned bound check before truncation (`DATA_RANGE`) |
| Queues | 16-byte TX/RX per engine, conservative same-edge rule from pre-edge occupancy, atomic 1..4 byte host batches |
| Time | 32-bit T(k), anchor (NOW/ADD_IMM/FROM_PAIR), WAITPIN latch, rollover |
| Scheduled actions | Two entries, 4-cycle minimum lead, half-range horizon, strict ordering, full-queue wait, firing on the exact tick, late-head invariant, scheduled SAMPLE latch |
| Pins | Owner NONE/A/B, ownership faults, centralized open-drain conversion (never drives one), release on HALT/STOP/fault |
| Faults | First-fault PC, word, time, code and mask preserved; additional-error flag |
| Events/markers | Two shared sticky flags, simultaneous post and take leaves the flag set; MARK records |
| Image CRC32 | Reflected 0xEDB88320 convention with the `123456789` check value |

## Boundary and what it does not model

The model's pin input is the synchronized view. The RTL's two-flop synchronizer delay is a constant offset that the comparison harness applies at the boundary. Host SPI framing, CRC16, the retry cache, capture/trace storage, emergency stop and `ena` are not modelled yet; `load()` stands for a completed, CRC-validated LOAD_BEGIN/WRITE_IMEM/LOAD_END.

## How it fits the verification plan

The model is the reference for three kinds of check: unit tests of each contract rule (`tests/test_engine.py`), protocol programs judged by independent peers (`tests/test_protocols.py`, including SPI modes 0–3 and I2C at 100/400 kHz), and, once RTL exists, a cocotb scoreboard that compares the RTL against the model on every edge. A test is only trusted if a deliberately broken version fails it; for example, slowing the I2C poll loop past 28 cycles makes the 400 kHz test fail as expected.

## Running it

```
cd model
python3 -m pytest -q tests        # unit + protocol tests
python3 -m progs.measure          # protocol budget tables
```

`progs/enc.py` is a small field packer used by tests and reference programs. It is not the project assembler.

## Interpretations that need a team decision

Writing the model required a definite answer wherever the contract is silent. The model currently implements the choice in the second column. Each row should be confirmed or changed in [decisions](../plan/decisions.md), and the RTL must match whichever is chosen.

| # | Question the contract leaves open | Model's current choice |
|---|---|---|
| Q1 | Does EVENT TAKE block until the flag is set, or consume it only if present? | Blocks until set, then clears |
| Q2 | Does a fallthrough past the last word, or a taken branch outside the image, still apply the instruction's own side effects? | No: faults `PC_RANGE` with no side effects. Not-taken branches are not checked |
| Q3 | Does a scheduled DRIVE also set output enable? | Yes: DRIVE sets value and enable for its mask; RELEASE clears enable |
| Q4 | Can a SCHED be admitted on the same edge that the head of a full queue fires? | No: occupancy is taken pre-edge (same conservative rule as the FIFOs), so admission happens one edge later |
| Q5 | Which code for an equal deadline: `ACTION_ORDER` or `ACTION_COLLISION`? | `ACTION_ORDER` |
| Q6 | Which code for a head found already late? | `INTERNAL_QUEUE` |
| Q7 | Does the arming observation of WAITPIN RISE/FALL count toward `WAIT_LIMIT`? | Yes |
| Q8 | Where does immediate SAMPLE put its result? | `R[rd] = pins & imm[7:0]` |
| Q9 | Does SHIFT TX change output enable? | No, value only; firmware enables with GPIO |
| Q10 | Check order for SCHED | Ownership and `SAMPLE_BUSY` first, then wait if full, then lead and ordering once there is space |
| Q11 | Does a scheduled SAMPLE need pin ownership? | No, sampling any pin is allowed |
| Q12 | Is an immediate pin write on the same edge as a firing scheduled SAMPLE a collision? | No, only DRIVE/RELEASE collide |
