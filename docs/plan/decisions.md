# Architecture decisions and remaining measurements

**Proposal P01, November 29:** [automated protocol debugging and reduced replay](../proposals/automated-protocol-debugging.md). Investigate an independent-target SPI demonstration using the version 0.1 engine, host and capture contracts. Search/reduction stay on the host; validate first with disclosed benchmark defects, then investigate existing implementations. This is a demonstration proposal rather than an ISA revision. The I2C baseline remains in scope. New hardware, equipment selection and performance claims require their own evidence.

Version 0.1 is the recommended implementation baseline selected while publishing the research pack at the user's request. Team review can revise it through an explicit new decision. Physical performance becomes settled only through the named experiments.

| ID | Decision | Rationale and consequence |
|---|---|---|
| D01 | Two identical PIO engines | Independent low-latency protocol tasks and reusable implementation. Build one first |
| D02 | SystemVerilog and Python tools | Preserve existing source/frontend and simplify first host/model stack |
| D03 | Two-cycle fetch/execute for ordinary instructions | Honest synchronous-SRAM timing, stable branch cost |
| D04 | Four 16-bit registers and 16-bit shifters | Supports small protocol state and byte/bit work |
| D05 | 32-bit instructions and 256-word target per engine | Encoding room for timing and data operations, pending memory study |
| D06 | Independent program SRAM paths | Removes inter-engine fetch contention |
| D07 | Shared 32-bit timebase, two actions per engine | Separates action retirement from instruction progress |
| D08 | Four-cycle action admission margin | Explicit queue timing promise to verify |
| D09 | Eight protected bidirectional protocol pins | Matches platform resource and keeps management separate |
| D10 | Centralized open-drain enforcement | One hardware invariant covers every opcode |
| D11 | SPI management with fixed frames and retry cache | Observable recovery and exactly-once accepted operations within one live session |
| D12 | Stateful peripheral fault experiments | Useful product demonstration grounded in request-dependent behavior |
| D13 | Calibrated dual-edge capture experiment | Potential measurement improvement, requires CDC and external validation |
| D14 | One-channel TDC feasibility study | Study gain and integration before adding area/physical risk |
| D15 | Host-side calibration and reduction | Avoid a new general-purpose CPU requirement |
| D16 | Independent peers and model plus focused formal checks | Covers shared-model mistakes and safety properties |
| D17 | Held-out firmware after freeze | Direct test of instruction-set generality |
| D18 | Exact revision for every claim | Prevent old physical/FPGA evidence from silently certifying new logic |

D01 supersedes the early one-engine recommendation in chat and the RV32E proposal mentioned by repository metadata. One engine was a learning/bring-up stage. Two engines are the product target. RV32E with timing peripherals remains a documented alternative, with examples such as [Polyglot](https://github.com/Tyler913/polyglot-protocol-emulator-jane-street-asic-competition). The existing info.yaml description is reconciled with the first functional top-level implementation.

The memory depth, clock and capture storage are target resources. Their public interfaces report capacity, so reducing storage need not change command meaning. Re-evaluate protocol image sizes and queue service before selecting a smaller candidate.

| Measurement | Owner role | Review date | Decision evidence |
|---|---|---|---|
| Program SRAM shape/access and power | Physical | Dec 6 | Selected macro views, routed result and load/readback |
| Clock and implementation margin | Physical/core | Dec 6, then each hardware revision | Setup/hold, constraints and protocol budget |
| Dual-edge period alignment | Measurement/verification | Dec 10 | Phase sweep, reconstruction and half-cycle timing |
| TDC candidate | Measurement/physical | Dec 6 | Coverage, preservation, calibration and validation plan |
| Trace bandwidth and depth | Core/tools | Dec 10 | Accepted-prefix and overflow stress |
| FPGA board capacity | Bench | Dec 2 | Synthesis fit and available equipment |
| Controller/driver contract | Bench/tools | Dec 10 | Public revision, recovery expectation and fixture |
| Final held-out protocol | Verification | After candidate freeze | Selection record and independent peer |

Earlier nominal figures such as one instruction per cycle, 100 ps bins, 50 MHz operation or an unconditional 10 ns timestamp were explanatory proposals. The current contracts and measured evidence replace those assumptions. [Research history](../research/history.md)

A decision amendment records trigger, alternatives, chosen behavior, affected files, migration and the test that determines success. Routine reversible changes within the user's authorized scope do not acquire a separate approval requirement from this document.
