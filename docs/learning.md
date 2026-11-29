# Concepts needed to work on this project

The project has two kinds of programming. SystemVerilog describes hardware. Engine firmware supplies the sequence that hardware executes. The assembler translates readable firmware into binary instructions. The host loader sends those instructions through the chip's management pins.

Start with a pin pulse. A register holds output value between clock edges. A counter measures elapsed cycles. A program counter identifies which instruction to execute. A decoder selects the operation. A state machine tracks whether the engine is fetching, executing or waiting.

Trace a program that sets a pin high, waits four additional cycles and sets it low. Include the two-cycle fetch/execute overhead. The interval seen on the wire depends on both the WAIT contract and the other instructions. Scheduled actions let firmware state the desired output tick explicitly.

A shifter handles serial data. For a byte transmitted least-significant-bit first, output bit zero, shift right, then repeat eight times. A receiver samples one bit at a time into its input shifter. A FIFO stores a sequence of bytes between the engine and host.

UART uses agreed bit duration and a start bit. SPI carries a clock on another wire and has four edge/polarity modes. I2C shares clock/data using pull-ups and drive-low/release behavior. Controller and target roles have different response-time obligations.

A simulator evaluates the circuit before fabrication. A testbench supplies a clock, host frames and external peers. Independent checks look at the output wires and decide whether the expected protocol happened at the right times. Waveforms explain failures, while automated assertions decide tests.

Synthesis converts RTL into gates. Physical implementation places cells and routes wires. Static timing checks modeled path delays. GDS is the physical layout. Precheck validates integration requirements. Gate-level simulation runs the built netlist. Each stage supplies evidence about a different property.

The capture unit is a stopwatch that records observations. Dual-edge capture adds observations on the falling clock edge. A delay-line TDC estimates time within a clock interval by measuring signal propagation. Both need explicit uncertainty and a safe crossing into ordinary logic.

An initial reading path is [architecture](architecture/overview.md), [ISA](architecture/isa.md), [timing](architecture/timing.md), [protocols](protocols/profiles.md), then [verification](verification/plan.md). Work through the first pulse and UART experiments before trying to optimize every block.

Exercises are to hand-trace one instruction loop, assemble it, run it on the independent model, decode its wire trace and compare the RTL. Then change the byte, timing, starting input phase and reset position. Explain every difference the test observes.
