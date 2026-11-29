# Milestones and work allocation

The November 29 [SPI debugging proposal](../proposals/automated-protocol-debugging.md) uses the existing experiment-tool window. Start its target contract and deterministic replay during bring-up, then qualify search/reduction in December 21–28 if SPI and reset are ready. Assign independent target and oracle roles before search implementation. [G0–G7](../bench/protocol-debugging-benchmark.md#milestones-and-acceptance) define its outputs. A commercial bug discovery and nanosecond stimulus hardware are not dependencies for release.

The plan begins November 29, 2026. Publication creates a shared specification and research base. Implementation results enter the [claims ledger](../verification/claims.md) as they are measured.

| Window | Integration milestone | Evidence to finish |
|---|---|---|
| Nov 29 to Dec 2 | Toolchain and contract experiments | Template run, interface review, opcode/model pulse example, first SRAM/area candidate |
| Dec 3 to Dec 10 | One engine and host, then two engines | Real-pin program load, UART firmware, lockstep core model and ordinary timing tests |
| Dec 11 to Dec 20 | Starter protocols and capture | Independent UART/SPI/I2C tests, register target, coarse trace and first board runs |
| Dec 21 to Dec 28 | Experiment tool and reduction | Controlled fault sweep, known defect found, reduced replay reproduced |
| Dec 29 to Jan 5 | Candidate freeze and extension | Stable machine contract, held-out firmware, primary bench demonstration |
| Jan 6 to Jan 12 | Release verification and physical qualification | Final flow, gate-level, proof and full protocol records on the candidate |
| Jan 13 to Jan 15 | Write-up and submission rehearsal | Fresh-checkout reproduction, complete public package, final form check |
| Jan 18 | Official deadline | Submission through the published process |

The TDC inclusion review is December 6. Dual-edge capture gets a separate review on December 10. Clock/memory decisions are reviewed with the first routed results by December 6. The exact dates are internal planning targets, with implementation status allowed to change the sequence.

| Role | Primary outputs | First task |
|---|---|---|
| Architecture and core | Machine contract, engine, event queues and integration | Validate opcode and timing examples |
| Firmware and host tools | Assembler, drivers, protocol images and reducer | Model UART plus frame codec |
| Verification | Independent model/peers, formal properties and mutants | Define pin-level acceptance before RTL |
| Physical implementation | SRAM integration, timing, flow and evidence | Minimal selected macro build |
| Bench and measurement | FPGA build, fixtures, capture calibration and demos | Inventory available equipment and synthesis fit |

These are ownership roles rather than assignments to named people. The repository lists Mahir Arora, Armaan Mathur, Vedant Neema, Victoria Tjhin and Tim Lam as authors. Team members should choose roles according to availability and share interface reviews.

Parallel work begins from common interface documents. The independent model owner and RTL owner work from the same semantics. Each protocol peer is implemented from its external specification. A programmer of the held-out extension receives the frozen toolchain and manual.

Each task has an output, acceptance check, evidence path and dependency. Suggested future directories are rtl under src, independent model under model, assembler/host under tools, programs under firmware, verification under test/formal, and run records under evidence. Create them with working functionality rather than empty placeholders.

At integration review, show what runs through the normal entry point, what changed, the test/proof results, resource impact and remaining gaps. Changes to an instruction, host command or timing promise update all affected documents and tests in the same revision.

A daily short status record should name completed work and the next dependency. Track actual bugs and decision reasons alongside source commits. Evidence that becomes stale after a hardware change is labeled historical until rerun.

If behind schedule, protect a working programmable baseline, correct pin/timing behavior, a useful independent protocol demo and a reproducible package. A smaller qualified candidate is a release option. Optional TDC, new roles and additional protocols depend on the corresponding evidence and remaining capacity.
