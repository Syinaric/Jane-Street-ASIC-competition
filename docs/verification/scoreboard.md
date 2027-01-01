# RTL scoreboard

The engine RTL (`src/engine/pemu_engine.sv` with the units in `src/fu/`) is checked against the independent [reference model](reference-model.md) on every clock edge. The model is the specification in executable form, so any difference is either an RTL bug or a question for the spec.

## How it works

1. A scenario runs on a `Recorder`, which is the model's `System` plus a log. For every edge it records what engine A saw (synchronized pins, host start/stop/clear, a TX byte, an RX read) and engine A's full state after the edge.
2. `tb_engine.sv` replays exactly those inputs into one RTL engine. It provides a synchronous-read program memory and the shared event flags, and prints the engine's state after every edge.
3. `scoreboard.py` compares the two, field by field and edge by edge, and reports the first difference with the surrounding edges and instructions.

Compared on every edge: time, state, PC, R0–R3, Z, LT, ISR, OSR, anchor, queued actions, pin value and enable, fault code, PC, word, time and mask, the additional-error flag, TX and RX counts, the RX head byte, event flags, whether an instruction committed, and markers.

Closed-loop peers, such as an SPI target answering the engine's clock, run against the model and their pin responses are replayed to the RTL. That is exact for as long as the two agree, and the first disagreement is what gets reported.

## Scenarios

| Kind | What | Count |
|---|---|---|
| Protocols | `firmware/*.pasm` assembled by `tools/pemu_asm`: UART TX at bit periods 16, 40 and 347 (115200 baud); UART RX with a ±2% peer; SPI modes 0–3 with and without WAIT; `spi_mode0.pasm`; the I2C monitor at 100 and 400 kHz | 17 |
| Directed | Every instruction family and every engine fault: ALU (all 16 operations), shifters, data memory, branches and LOOP, GPIO and ownership, samples, time and anchor, scheduled DRIVE/RELEASE/SAMPLE, late, order, collision and sample-busy faults, an action due on the HALT edge, WAIT lengths, WAITPIN levels, edges and latch, timeouts at limits 1–9 for level and edge modes, events, FIFOs, illegal words, PC range, host stop, clear and restart | 39 |
| Random | 100 constrained-random programs, 2,000 edges each, with random pin activity, host TX/RX traffic, occasional host stops, and a restart after every halt or fault | 100 |

Totals: **156 scenarios, 230,250 edges, 36,454 committed instructions, 0 mismatches.** Every opcode commits hundreds of times or more. Every fault the engine raises is reached: ILLEGAL, PC_RANGE, DATA_RANGE, PIN_OWNERSHIP, ACTION_LATE, ACTION_ORDER, ACTION_COLLISION, SAMPLE_BUSY and WAIT_TIMEOUT. EMERGENCY_STOP and EXECUTION_GUARD belong to the system level; INTERNAL_QUEUE cannot occur while admission checks hold.

## Does it catch bugs?

Ten realistic bugs were injected into the engine, one at a time:

| Injected bug | Caught |
|---|---|
| LT flag inverted | Yes |
| Collision check removed | Yes |
| Edge WAITPIN armed on the first evaluation | Yes |
| Scheduled action fires on the HALT edge | Yes, after adding the directed case it exposed |
| PULL into OSR high byte lands in the low byte | Yes |
| LOOP exits one iteration late | Yes |
| Scheduled SAMPLE ignores its mask | Yes |
| Fault time off by one | Yes |
| Equal deadlines accepted | Yes |
| Host stop leaves pins driven | Yes |

The fourth row is how the suite improved: the first run missed it because no scenario scheduled an action due on exactly the edge HALT commits. `action_due_on_halt_edge` now covers it, and a guard test checks that the scenario really lines up.

## What the scoreboard found in the units

Where a unit in #2 differs from the model, the engine adapts, and the scoreboard confirms the combination is exact:

| Unit | Difference | Engine handling |
|---|---|---|
| `wait_unit` | `wait_done` is also high on a timeout | Done is `wait_done && !wait_timeout` |
| `wait_unit` | Edge modes can match on the first evaluation | Edge WAITPIN starts the unit on the second evaluation |
| `wait_unit` | The timeout fires one evaluation after the limit | `timeout_val` is shortened; limits of 1 and 2 are checked in the engine |
| `io_shift` | ISR stops after 16 bits; no raw OSR/ISR outputs | The engine keeps its own two 16-bit shift registers |

These are listed as optional unit changes in [engine interfaces](../architecture/engine-interfaces.md).

## Running it

```
python -m pytest -q test/scoreboard     # needs iverilog and src/fu
```

The whole suite takes about 25 seconds. CI runs it in `.github/workflows/rtl-units.yaml`.

## Limits

- One engine. The two-engine top level needs pin control and the shared timebase.
- Pins are the synchronized view. The two-flop synchronizers live in `pin_ctrl`.
- RTL simulation only. Gate-level simulation of the hardened netlist comes after hardening.
