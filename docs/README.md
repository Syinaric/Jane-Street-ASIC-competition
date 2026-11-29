# Team documentation index

Read the mission, architecture overview, and first 72 hours before choosing an implementation task. The specifications describe the version 0.1 baseline. Physical resource choices and optional timing features have named experiments and decision dates.

**New team idea, November 29:** read the [automated debugging proposal](proposals/automated-protocol-debugging.md), its [implementation contract](software/protocol-debugging.md), [benchmark gates](bench/protocol-debugging-benchmark.md), and [additional research](research/automated-debugging.md). This develops the existing experiment/reduction direction into a proposed SPI demonstration. It preserves the I2C baseline and adds no implemented capability in this revision.

| Order | Document | What it settles |
|---|---|---|
| 1 | [Mission](plan/mission.md) | Product, users, scope, competitive argument |
| 2 | [Requirements](plan/requirements.md) | Official constraints and team acceptance targets |
| 3 | [Architecture](architecture/overview.md) | Blocks, interfaces, resources and execution flow |
| 4 | [ISA](architecture/isa.md) | Instruction encoding, behavior, invalid cases and timing |
| 5 | [Time and events](architecture/timing.md) | Clock labels, anchors, deadlines, event queues and rollover |
| 6 | [Pins and reset](architecture/pins-and-reset.md) | Pin assignment, ownership, open drain, synchronization and recovery |
| 7 | [Memory](architecture/memory.md) | Program loading, validity, device data and SRAM qualification |
| 8 | [Host interface](architecture/host-interface.md) | SPI frames, commands, retries, streaming and state transitions |
| 9 | [Protocols](protocols/profiles.md) | UART, SPI, I2C and held-out extension acceptance |
| 10 | [Capture](timing/capture.md) | Records, bandwidth, coarse/dual-edge timestamps and calibration |
| 11 | [TDC](timing/tdc-review.md) | Full audit of the supplied notes and a bounded experiment |
| 12 | [Software](software/experiments.md) | Assembler, driver, experiment schema, outcome checks and reduction |
| 13 | [Verification](verification/plan.md) | Models, protocol peers, formal properties, mutants and gates |
| 14 | [Claims](verification/claims.md) | Implementation status and evidence required for each claim |
| 15 | [Physical flow](physical/implementation.md) | Tools, SRAM, constraints, routing, sign-off and artifacts |
| 16 | [Bench](bench/demonstrations.md) | Equipment, independent peers, flagship experiment and replay |
| 17 | [Roadmap](plan/roadmap.md) | Dates, tasks, ownership roles and integration |
| 18 | [First 72 hours](plan/first-72-hours.md) | Immediate runnable experiments and outputs |
| 19 | [Decisions](plan/decisions.md) | Adopted choices, changed assumptions and measured decisions |
| 20 | [Risks](plan/risks.md) | Risks, detection and recovery routes |
| 21 | [Submission](plan/submission.md) | Release, reproducibility and final form checklist |
| 22 | [Learning guide](learning.md) | Short path through the concepts used by this design |
| 23 | [Sources](research/sources.md) | Primary references and their limits |
| 24 | [Competitors](research/competitors.md) | Observations that shaped the architecture |
| 25 | [Repository inventory](research/repository-inventory.md) | All 121 screened candidates and README access |
| 26 | [Past selections](research/past-selections.md) | What the organizers praised and its relevance |
| 27 | [Research history](research/history.md) | Earlier proposals, corrections and remaining uncertainty |
| 28 | [Original timing notes](research/sub-cycle-timestamps-team-notes.txt) | Supplied teammate document preserved verbatim |

Sources support external facts. Behavioral rules introduced by this team are identified as architecture version 0.1 decisions. A test plan is evidence of intended verification. A passing result needs the tested commit, tool versions, configuration and logs.

The source snapshot at the start of this documentation work is f16533d4b1004a404522c082aceeca90d1076a5f. It contains the renamed SystemVerilog template and enabled slang synthesis frontend. The template test uses a 100 kHz simulation clock while the physical configuration requests 50 MHz. Those exercise different conditions.

This pack is documentation and design work. Follow the [development guide](development.md) for the existing executable template.
