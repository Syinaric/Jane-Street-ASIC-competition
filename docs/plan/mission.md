# Mission and product scope

Build a reusable protocol emulator for engineers testing embedded controllers and device drivers. A user writes or selects a device program, uploads it, sends normal transactions from an independent controller, and changes a precisely defined response to investigate recovery behavior.

The central demonstration is an I2C register device. Its registers hold state across transactions. It accepts writes and returns request-dependent data. A trial can reject a selected address/data acknowledgement or stretch a selected clock interval. Capture records the conversation. The host checks an explicit outcome and reduces a failing scenario to a shorter reproducible case.

This direction combines programmable I/O with an experimental workflow. Comparable elements already exist in public entries, including capture, fault injection, device impersonation and automated fuzzing. Our competitive bet is the quality of the integrated tool, independent bench results, the usefulness of a reproduced failure, and the clarity of the implementation evidence.

| Baseline outcome | Acceptance |
|---|---|
| Protocols supplied by uploaded programs | UART, SPI and I2C use the same hardware build |
| Input-dependent device behavior | Fresh requests change replies without rebuilding RTL |
| Stateful peripheral model | A write affects a later read, including across repeated START |
| Precise scheduled actions | Accepted actions occur on their specified internal clock edge |
| Controlled faults | A named transaction/byte/edge can be altered reproducibly |
| Observable experiments | Trace completeness, errors, timestamps and configuration are exportable |
| Extension | A protocol chosen after the baseline freeze runs as firmware |
| Reproducible result | A fresh checkout can reproduce a simulated demonstration |
| Practical bench | The same engine logic is exercised against an independent controller |
| Manufacture-ready package | Final submitted revision satisfies the official flow |

Two engines allow cooperation and simultaneous activity on disjoint pins. This is a bounded concurrency claim. With eight shared bidirectional pads, allocation and timing determine which protocol combinations fit.

The first firmware targets are 8N1 UART, four-mode SPI and single-controller I2C register transactions. Additional rates and roles are introduced after their cycle budgets and test peers exist. The [profiles](../protocols/profiles.md) specify the precise progression.

Dual-edge capture is justified by a measurement experiment. A TDC is an optional physical research block. GPS discipline, trading-related demonstrations, Ethernet, USB, protocol inference and fine-delay outputs remain possible later directions. Each would need its own scope, electrical interface and evidence. Their inclusion depends on demonstrated benefit and release capacity.

The project uses SystemVerilog for the chip and Python for the first assembler, model, host library and experiment runner. This preserves the existing repository frontend choice and keeps the initial toolchain accessible. The board microcontroller provides management and calibration computation.

A real defect in an existing driver would strengthen the demonstration, but discovery is uncertain. The guaranteed engineering target is to find known injected defects and produce a small replay. Unexpected hardware behavior must be described against the applicable driver contract before calling it a bug.

The public story should show a request, a controlled response change, the resulting behavior, a reduced replay and the evidence that the emulator itself behaved correctly. [Past selections](../research/past-selections.md) explain why this presentation fits the organizers' stated interests.
