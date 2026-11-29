# Precision Timing Protocol Emulator

We are designing a programmable chip that can imitate electronic devices, introduce controlled communication faults, and record how another device responds. Uploaded firmware supplies UART, SPI, I2C, and future protocol behavior.

The engineering baseline is two identical programmable I/O engines, SRAM instruction storage, scheduled pin actions, device-state memory, and timestamped capture. Calibrated dual-edge capture is an experiment with an explicit acceptance test. A delay-line time-to-digital converter is a separate feasibility study.

**Current implementation status — November 28, 2026.** The synthesizable top is the Tiny Tapeout example adder. The project-specific RTL, tools, firmware, and validation described below are planned. The existing 50 MHz configuration is a build constraint. Architecture version 0.1 is the implementation specification published with this research pack.

The description in info.yaml names the earlier RV32E proposal. [The decision record](docs/plan/decisions.md) adopts two PIO engines for the implementation plan and records the metadata reconciliation needed with the first functional implementation.

**New proposal — November 29:** [Automated protocol debugging and reduced replay](docs/proposals/automated-protocol-debugging.md). Explore an independent SPI target, detect a defined failure, simplify its state/timing-dependent trigger, and export a replay. The proposal includes a disclosed benchmark, an existing-device investigation, architecture limits and acceptance gates. No measured findings are claimed yet.

| Team member needs | Start here |
|---|---|
| Understand the project and its competitive argument | [Mission and scope](docs/plan/mission.md) |
| See every document and its reading order | [Team documentation index](docs/README.md) |
| Build the hardware | [Architecture](docs/architecture/overview.md), [execution and instructions](docs/architecture/isa.md), [timing](docs/architecture/timing.md) |
| Build programming and experiment tools | [Host interface](docs/architecture/host-interface.md), [software and experiments](docs/software/experiments.md) |
| Implement protocol firmware | [Protocol acceptance profiles](docs/protocols/profiles.md) |
| Work on the teammate's timing research | [Capture and calibration](docs/timing/capture.md), [TDC review](docs/timing/tdc-review.md) |
| Check correctness and manufacture readiness | [Verification](docs/verification/plan.md), [physical implementation](docs/physical/implementation.md) |
| Choose and run hardware demonstrations | [Bench and demonstrations](docs/bench/demonstrations.md) |
| Pick the next task | [Milestones and work allocation](docs/plan/roadmap.md), [first 72 hours](docs/plan/first-72-hours.md) |
| Understand prior work | [Competitor analysis](docs/research/competitors.md), [121-repository inventory](docs/research/repository-inventory.md), [past selections](docs/research/past-selections.md) |
| Check what is established | [Evidence and claims](docs/verification/claims.md), [decisions and open measurements](docs/plan/decisions.md) |
| Find original references | [Primary sources](docs/research/sources.md) |

The full product flow is an experiment description on a laptop, assembled firmware loaded through a board microcontroller, autonomous execution on the chip, timestamped results returned to the laptop, and a reduced replay when a stated failure occurs. The flagship example is a register-based I2C peripheral that can selectively delay or reject a transaction while an independent controller runs its normal driver.

The final competition submission needs a public source repository, usable programming tools and examples, a passing Tiny Tapeout layout/precheck, and an account of verification. The public deadline is January 18, 2027. See the concise [official requirements record](docs/plan/requirements.md) for the authoritative source and outstanding submission details.

Tiny Tapeout template attribution and Apache-2.0 licensing are retained in [LICENSE](LICENSE). The original template setup instructions are preserved in the [development guide](docs/development.md).
