# Bench plan and flagship demonstrations

The [new SPI debugging proposal](../proposals/automated-protocol-debugging.md) extends this plan with an independent physical target, disclosed faulty/fixed benchmarks, structured search and timing-aware reduction. Follow its [fixture and acceptance gates](protocol-debugging-benchmark.md). The I2C milestones below remain the initial integrated demonstration; fine capture remains a separate qualification task.

The first bench should use an FPGA containing the same engine, timing, pin and management logic as the ASIC candidate, with explicit memory technology adapters. Choose the FPGA after a synthesis resource estimate. Record any reduced configuration and the limits of its comparison.

Equipment needs are an FPGA board, a management microcontroller, an independent protocol controller, appropriate pull-ups/level conversion, and an external waveform instrument. Hardware identity, logic voltage, wiring and instrument sample rate belong in each run. Finer timing claims require an instrument and source capable of resolving the proposed improvement.

Demonstration 1 loads a UART program through the full management path, sends all bytes with a useful data pattern, receives them on an independent UART, and captures the actual output. Repeat after reset/reload and at an alternate supported rate. This is the initial hardware bring-up.

Demonstration 2 emulates the published 16-register I2C device. A separate controller uses a small driver to read ID, change configuration and read back state. Show a repeated START transaction and a response that depends on prior writes. Document the driver's revision and recovery requirements.

Demonstration 3 changes one selected behavior. Reject the third address acknowledgement or stretch a selected low clock interval. Sweep the chosen parameter and log each result. Use a deliberately faulty driver first to establish that the runner detects an actual contract failure. For existing drivers, distinguish documented failure from legitimate implementation variation.

Demonstration 4 reduces that failing conversation. Show the initial sequence, reduced sequence, fault parameters and repeated reproduction rate. A fresh controller/emulator reset is performed before each candidate. A teammate runs the replay bundle without guidance from its author.

Demonstration 5 demonstrates the value of finer capture. Vary an incoming edge across a clock period and compare coarse and dual-edge timestamps with an independent reference. A TDC variant is added only if its own experiment qualifies. Show bias, spread, outliers, event losses, calibration and clock conditions.

Demonstration 6 adds a held-out protocol after freezing the candidate. The proposed first extension is a single-device 1-Wire Read ROM implementation, subject to being unused during baseline development. Keep the hardware commit fixed, identify firmware word count and use an independently written peer.

The two-engine concurrency experiment runs disjoint-pin programs alone and together. Compare event timing and decoded data under the same inputs and clock. The declared pin sets, FIFO service conditions and program-memory configuration accompany the result.

A useful measurement matrix varies protocol rate, relative phase, payload, fault location, fault duration, reset position, controller implementation and host service gaps. Use deterministic seeds for randomized conditions, while storing actual external traces for hardware repeatability.

The flagship review sequence should fit a few minutes. Show healthy behavior, introduce a controlled change, show the declared failure, inspect the trace, replay the reduced case, then explain the machine and verification that make the result trustworthy.

An external analyzer supplies an independent view of pins. On-chip capture is part of the product and can itself be wrong. Compare it against the external view before relying on it to judge the other device. A slow analyzer can establish byte-level behavior while remaining insufficient for nanosecond timing claims.

A simulation-only fallback keeps all commands, images and oracle behavior reproducible with the model and RTL. It is labeled according to that evidence level. The competition can accept simulation/flow evidence, while this project's competitive plan includes a real bench. [Official FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq)
