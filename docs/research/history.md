# Research history and corrections

The discussion began with a beginner explanation of protocol emulators, UART, pin timing, Verilog, counters, state machines, program memory and assemblers. The first practical milestone remains a loaded program that produces a verified pin pulse and then a UART byte.

The early architecture suggestion was one PIO-style engine with an edge-relative timer. It was a manageable way to learn and build. As the public survey expanded, it became clear that timers, multiple engines, late-added protocols, inference and capture were already well represented.

The product recommendation evolved into two programmable engines with stateful peripheral behavior, scheduled actions, capture and an experiment/replay/reduction workflow. Its competitive argument rests on usefulness and independently checked results. Several existing projects have overlapping ideas, which are described in the competitor analysis.

An early fourth-protocol suggestion was I2S output. The later suggestion was a 1-Wire target because it tests reactive timing and line release. A genuinely held-out final selection depends on which protocols influenced the core implementation. The [profiles](../protocols/profiles.md) specify the current extension plan.

The team-provided timing notes introduce calibrated dual-edge capture, a delay-line TDC, potential GPS/time-sync applications and an RV32E area experiment. The review preserves the ideas and corrects sampling, calibration, uncertainty, span and evidence assumptions. Calibration initially runs on the host in the current architecture.

The existing repository names RV32E in metadata and uses a SystemVerilog top with slang enabled. Its implemented logic is still an adder. The new architecture documents choose two PIO engines as the planning baseline and record the metadata update with implementation. They do not treat an existing processor implementation as removed.

The official November update changed the area guidance to confirmed 8x4 tiles and moved the relevant template support onto main. Some surveyed repositories still refer to 6x4, older branches or historical physical geometry. The official requirement and pinned tool's actual floorplan must both be checked.

A 50 MHz clock was used in explanatory examples and remains the existing repository's nominal constraint. The current resource study starts at 40 MHz. Operation at either speed needs routed timing and protocol evidence. The 100 ps TDC figure is an experimental target, with precision and accuracy assessed separately.

The supplied dual-edge sketch is conceptual. Correct implementation needs aligned sample history, coarse-period association and metastability-aware crossing. Equal numbers of synchronizer registers do not guarantee identical event-detection latency.

An earlier shorthand of one instruction per tick is replaced by the explicit two-cycle synchronous-memory machine, with separately specified waits. Instruction timing is a design choice, with no general PIO rule requiring every command to finish in one system-clock cycle.

Competitor README counts establish search coverage. They do not count official entrants. Readme screening, selected source inspection, executable verification and physical measurement are different evidence levels. This pack records which work was actually done.

The research pack is authored with AI assistance from the conversation, supplied notes, repository inspection and the linked references. Team members should add their own implementation, review, measurement and AI-use records as the project progresses.
