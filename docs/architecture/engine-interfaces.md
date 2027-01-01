# Engine and unit interfaces

**Status: proposal for sign-off by the integration and functional-unit owners.** This page says how one engine connects to the functional units in `src/fu/` and to pin control. The units keep their own module and port names; the engine adapts to them. Behaviour still comes from [isa](isa.md), [timing](timing.md), [pins and reset](pins-and-reset.md) and [memory](memory.md), and the [reference model](../verification/reference-model.md) is the executable answer key.

## Design principles

Each boundary follows from what the competition judges, in their order: flexibility first, then demonstrated protocols, unique capabilities, and how the design is built and verified.

1. **Protocols are programs; units are generic.** No unit knows about UART, SPI or I2C, so a protocol nobody planned for needs only a new program. The 16-operation ALU (bit reverse, byte swap, popcount for parity, rotates) widens what firmware can do without protocol-specific hardware.
2. **Exact-cycle timing is a hardware guarantee.** A program says "change these pins at anchor + n" and it happens on that edge or the engine faults. This is our answer to "what would you do differently from PIO/PRU".
3. **No unit adds a cycle.** Units answer combinationally or update on the commit edge, so every instruction keeps its fixed cost (2 cycles, WAIT n = 2 + n) whatever unit it uses.
4. **Nothing changes until an instruction commits.** The engine checks every fault condition first and raises a unit's strobe only on the commit edge, so a fault never leaves half an instruction behind.
5. **Small units with one job each,** unit-tested against the model before the engine exists.

## Modules and owners

| Module | File | Owner | Status |
|---|---|---|---|
| `pemu_pkg` | `src/engine/pemu_pkg.sv` | Integration | Shared constants, named as in the ISA |
| `pemu_decode` | `src/engine/pemu_decode.sv` | Integration | Done. Matches the model on 967,504 words |
| `pemu_engine` | `src/engine/pemu_engine.sv` | Integration | Done. Matches the model on every edge of 157 scenarios ([scoreboard](../verification/scoreboard.md)) |
| `alu` | `src/fu/alu.sv` | Functional units | Done. Matches the model on 51,200 vectors in iverilog, Verilator and the synthesised netlist |
| `io_shift` | `src/fu/io_shifter.sv` | Functional units | Drafted; the engine keeps its own two shift registers until the change below |
| `wait_unit` | `src/fu/wait_unit.sv` | Functional units | Drafted |
| `sched_unit` | `src/fu/sched_unit.sv` | Functional units | Drafted |
| `fifo` | `src/fu/fifo.sv` | Functional units | Drafted; used as 16 × 8-bit TX and RX queues |
| `pin_ctrl` | `src/pin_control/pin_control.sv` | Functional units | Drafted; two-engine ownership to add |
| timebase | to be added | Functional units | Shared 32-bit counter, one for both engines |

Still to define: the two-engine core (timebase, pin control, event flags, both engines), the management block (host SPI, command handling, program memory) and capture.

## Conventions

1. **One clock.** Every register uses `clk`. Host SPI is oversampled, not a second clock domain.
2. **Reset** is asynchronous and active low (`always_ff @(posedge clk or negedge rst_n)`), as in `src/fu/`. Every register has a reset value. After reset the engines are stopped and pins are released.
3. **Pre-edge view.** Decisions use register values before the edge; state changes on the edge.
4. **Check, then commit.** The engine raises a unit's request (`req_valid`, `start_wait`, `osr_load`, `push`, ...) only on the edge the whole instruction commits.
5. **Tools.** Code passes Icarus Verilog (`-g2012`, used in CI), Verilator lint and Yosys. Refer to package constants as `pemu_pkg::NAME`; Yosys's built-in reader rejects `import` inside a module.

## How the engine drives each unit

| Unit | From the instruction | Back to the engine |
|---|---|---|
| `alu` | `alu_op = opt[3:0]`, `op_a = R[rd]`, `op_b = opt[6] ? imm : R[ra]` | `result` to R[rd] except for CMP; Z = `flag_z`; LT = `!flag_c` after CMP, cleared by every other ALU op. C, N and V stay inside the ALU |
| OSR / ISR | Kept in `pemu_engine` for now (two 16-bit registers). With `io_shift`: `shift_dir = !opt[2]`, TX pin `imm[2:0]`, RX pin `imm[5:3]`, PULL loads `data_in` with a count of 16 | The TX bit goes to pin control on the commit edge; `shift.clear` clears both registers |
| `wait_unit` | WAIT n: delay mode, `wait_ticks = n`, no timeout. WAITPIN LOW/HIGH: level mode with a one-pin mask, started on the first evaluation, `timeout_val = WAIT_LIMIT − 1`. RISE/FALL: edge modes, started on the second evaluation, `timeout_val = WAIT_LIMIT − 2`. Shorter limits are checked in the engine | `wait_done && !wait_timeout` moves the engine on that edge (`wait_done` is also high on a timeout); `wait_timeout` raises WAIT_TIMEOUT. With `latch`, the engine sets anchor = now on the done edge |
| `sched_unit` | `DEPTH = 2`, `PAYLOAD_W = 18` carrying `{kind, mask, value}`. The engine keeps the anchor and passes `offset_ticks = (anchor + imm) − now`, so the stored deadline is exactly anchor + imm | `fire_valid` / `fire_payload` on the due edge go to pin control (DRIVE, RELEASE) or the sample latch (SAMPLE) |
| `fifo` ×2 | `WIDTH = 8`, `DEPTH = 16`; host pushes TX and pops RX, the engine pops TX on PULL and pushes RX on PUSH | `count`, `full`, `empty` to status and to PULL/PUSH blocking |

Checks the engine does before raising `req_valid` on SCHED, in the model's order: pin ownership (DRIVE and RELEASE only), sample already pending (SAMPLE_BUSY), queue full (SCHED waits), lead below 4 cycles (ACTION_LATE), deadline not after the newest queued action (ACTION_ORDER). The engine keeps the newest deadline itself, so `sched_unit` needs no extra port. An immediate pin write (GPIO, or SHIFT TX) to a pin that a DRIVE or RELEASE fires on in the same edge raises ACTION_COLLISION.

## Unit changes

The engine already works with the drafts in #2 exactly as they are: where a unit differs from the model, the engine adapts, and the scoreboard confirms the result. These changes would make the engine smaller or are needed for two engines:

| Unit | Change | Why |
|---|---|---|
| `sched_unit` | Take `now` as an input from the shared timebase instead of counting internally | Needed for two engines: both must see one count. Also saves a 32-bit counter per engine |
| `io_shift` | Add outputs for the raw `osr` and `isr`, and keep shifting the ISR past 16 bits (it holds the newest 16) | Optional. MOV and PUSH use the raw values, and SPI firmware shifts more than 16 bits between clears. With this change the engine can use `io_shift` instead of its own registers |
| `wait_unit` | Edge modes match only after the arming cycle; timeout on the evaluation that reaches the limit | Optional. The engine compensates today (delayed start, shortened timeout); with this change that logic goes away |
| `pin_ctrl` | Per-pin owner (none, A, B) from config; each pin takes its owner's `out_val`/`out_oe` (or its requests); open drain; release | Needed for two engines. Only the owner may drive a pin |

The engine gives pin control two views of the same thing. `out_val` and `out_oe` are its resolved intent after every edge, already combining GPIO writes, SHIFT TX, firing actions and release; the simplest `pin_ctrl` muxes these by owner. The request bundle (`pin_dec_*`, `pin_oe_*`, `pin_tx_*`, `act_*`, `pin_release`) is there for a `pin_ctrl` that keeps its own output registers with priority tiers. Either way the engine has already detected ownership and collision faults, so `pin_ctrl` only selects each pin's owner and applies open drain.

## Timing between the engine and its units

| Path | Contract |
|---|---|
| Instruction memory | Synchronous read: address on the FETCH edge, word valid for the EXEC edge |
| ALU | Combinational; result and flags written on the commit edge |
| Shifters | The TX bit is the one a SHIFT TX emits on its commit edge; `out_val` holds it from that edge |
| Wait unit | `wait_done` / `wait_timeout` are combinational for the current edge, so WAIT n totals 2 + n cycles |
| Timing unit | The engine checks admission while SCHED is in EXEC; the queue updates on `req_valid`. The head fires on the edge where now equals its deadline |
| Pins | Output registers in `pin_ctrl` update on the edge after the request, a constant one-cycle latency that the scoreboard records |
| Inputs | Two synchronizer flops in `pin_ctrl`; `pins_sync` is what every unit sees |

## Debug outputs for the scoreboard

`pemu_engine` exposes `dbg_commit`, `dbg_pc`, `dbg_ir`, `dbg_regs`, `dbg_z`, `dbg_lt`, `dbg_isr`, `dbg_osr`, `dbg_anchor`, `dbg_queue_count` and `dbg_time`. The scoreboard compares them with the reference model every edge. The top level leaves them unconnected, so synthesis removes them.

## Decisions needed

| # | Question | Proposal |
|---|---|---|
| I1 | Reset style | Asynchronous active low, as the units already use |
| I2 | Where do the pin output registers live? | Either works: `pin_ctrl` muxes the engine's `out_val`/`out_oe` by owner (simplest), or keeps its own registers fed by the requests |
| I3 | One-cycle registered pad latency | Accept, and record it in the timing contract |
| I4 | `prog_len` width | 9 bits, so a full 256-word image is representable |
| I5 | Reference-model questions Q1–Q12 | Answer them first; Q3 to Q6 touch `sched_unit` and `pin_ctrl` |
| I6 | ISA additions | The 16-op ALU is adopted. Further additions when a protocol measurement shows the need |
