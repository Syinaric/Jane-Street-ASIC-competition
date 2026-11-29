# Architecture version 0.1

The chip contains two identical programmable I/O engines, an independent management interface, a shared timebase, scheduled-action hardware, protected pin control and passive event capture. Protocol sequencing lives in loaded firmware.

**Status.** This is the design baseline for implementation. The current RTL remains the template adder. Resource sizes below are initial targets that the first physical experiments must qualify.

~~~mermaid
flowchart TD
    Laptop[Assembler and experiment runner] --> Board[Board microcontroller]
    Board --> Host[SPI management and command validation]
    Host --> A[Engine A]
    Host --> B[Engine B]
    MA[Program SRAM A] --> A
    MB[Program SRAM B] --> B
    A --> EA[Scheduled actions A]
    B --> EB[Scheduled actions B]
    Time[32-bit timebase] --> EA
    Time --> EB
    EA --> Pin[Ownership and open-drain control]
    EB --> Pin
    Pin <--> Device[Independent controller or peripheral]
    Pin --> Capture[Timestamp capture and trace memory]
    Capture --> Host
~~~

| Block | Version 0.1 contract |
|---|---|
| Engines | Two separate fetch/execute machines in the main clock domain |
| General registers | Four 16-bit registers per engine, R0 through R3 |
| Serial data | One 16-bit input shifter and one 16-bit output shifter per engine |
| Program | Up to 256 32-bit instruction words per engine |
| Device state | 64 byte-addressed bytes per engine |
| Host queues | Separate 16-byte TX and RX queues per engine |
| Timing | One free-running 32-bit counter and one 32-bit anchor per engine |
| Scheduled actions | Two pending actions per engine with ordered deadlines |
| Pin fabric | Eight bidirectional pads with exclusive ownership per pad |
| Trace | Target 64 records of 64 bits with a four-record ingress queue |
| Control link | SPI mode 0, fixed 16-byte command/response frames |
| Physical starting point | CMOS5L, 8x4 maximum, evaluate at 40 MHz |
| Fine timestamping | Dual-edge feasibility profile, optional one-channel TDC experiment |

Program SRAMs use separate read paths so one engine cannot delay another's instruction fetch. Host writes use the stopped engine's port. SRAM and trace macro shapes depend on the pinned PDK and early integration results. The memory experiment compares the target against a smaller 128-word configuration, while retaining instruction width and command semantics.

An engine fetches an instruction from synchronous memory, decodes it and commits its effect. Ordinary instructions retire every two main-clock cycles. WAIT, pin waits, queue operations, barriers and full action queues have explicit blocking behavior. Their stall conditions and timeouts are part of the instruction contract. A scheduled action is retired by dedicated timing hardware while the instruction machine may be waiting.

The host can load code, initialize device state, assign pins, enqueue payload, arm capture and start a trial. During a trial, the engine must make immediate protocol responses without a laptop round trip. The host drains queues or trace according to a declared bandwidth budget.

A default trial loads both programs while stopped, verifies their images, initializes state, grants disjoint pin masks and starts both engines with one management command. A common START_BOTH edge supports meaningful timing comparisons. Program and device-data writes to a running engine are rejected. Debug snapshots identify the counter tick at which they were taken.

The shared pin fabric receives immediate and scheduled intents from each engine. Reset, deselection, emergency stop and engine faults take precedence. Open-drain conversion is applied once at the final pad control. Engine code cannot bypass ownership or directly drive a one in open-drain mode.

Capture observes input samples and event markers through its own ingress path. Program execution continues when the trace drains. If storage cannot keep up, capture stops, latches a truncation reason and records the first lost timestamp in status. The experiment runner treats an incomplete trace according to the outcome contract.

The [ISA](isa.md), [timing contract](timing.md), [pin rules](pins-and-reset.md), [memory map](memory.md), and [host protocol](host-interface.md) define the interfaces different teammates can implement independently. Any change to those interfaces increments the architecture version and updates the model, firmware, tests and migration note together.

The choice borrows programmable pin operations and explicit timing from [RP2040 PIO](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) and deterministic I/O processing from [TI PRU](https://software-dl.ti.com/mcu-plus-sdk/esd/AM243X/latest/exports/docs/api_guide_am243x/COMPONENT_PRU_GUIDE_INTRO.html). Our selected product emphasis is stateful peripheral emulation with measurable, replayable experiments.
