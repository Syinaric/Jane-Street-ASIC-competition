# Competition requirements and team acceptance

Reviewed November 28, 2026.

Officially, the entry is an open-source, general-purpose protocol emulator that can support new protocols after fabrication. Use Tiny Tapeout's IHP CMOS5L flow. The confirmed maximum allocation is 8x4 tiles. The current template main branch targets CMOS5L. The deadline is January 18, 2027. Each team submits one entry.

Submission includes a public repository with RTL, tests, passing GDS/precheck, architecture and instruction documentation, a programming toolchain, example programs and a verification write-up. Describe AI use. Gate-level simulation is strongly recommended. A video and FPGA prototype are optional.

Judging has no fixed weights. Reprogrammability is the main criterion. Demonstrated protocols, unique capabilities, design/verification methods and readable explanation also matter. The organizers suggest starting with UART, SPI and I2C and set no mandatory clock or protocol speed. External pull-ups, transceivers and level conversion are allowed when documented. Selection is planned for early February, with roughly four designs and a March shuttle target subject to schedule.

The public article still promises a final submission form later. It does not specify a cutoff timezone. Check the page and team signup email before release. [Official announcement and FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/)

| Team requirement | Implementation document | Evidence |
|---|---|---|
| Two reprogrammable engines | [Architecture](../architecture/overview.md) | Reload with two independent firmware images |
| Working starter protocols | [Profiles](../protocols/profiles.md) | Independent pin-level peers |
| Request-dependent state | [Memory](../architecture/memory.md) | Write then read a changed value |
| Fault experiment and reduction | [Software](../software/experiments.md) | Original and reduced case reproduce the same signature |
| Coarse capture | [Capture](../timing/capture.md) | Phase sweep, no silent record loss |
| Scheduled output | [Timing](../architecture/timing.md) | Boundary and fault-priority checks |
| Pin safety | [Pin contract](../architecture/pins-and-reset.md) | Formal properties and directed tests |
| Real bench | [Demonstrations](../bench/demonstrations.md) | Independent controller and external traces |
| Physical feasibility | [Implementation](../physical/implementation.md) | Routed timing, connectivity and official precheck |
| Reproducible submission | [Release checklist](submission.md) | Exact revision and pinned dependency records |

Team targets in this table are project choices. The 40 MHz evaluation target, 16-bit datapath, instruction encoding, memory depths and protocol profiles come from our design plan. The official article remains the source of competition constraints.
