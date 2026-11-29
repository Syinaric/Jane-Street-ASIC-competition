# Precision Timing Protocol Emulator

## How it works

The current synthesizable design is the Tiny Tapeout example adder: uo_out is the eight-bit sum of ui_in and uio_in. Bidirectional outputs and enables are zero. This is the implementation status of the documentation publication, not the intended finished emulator.

The planned product uses two programmable I/O engines, scheduled pin actions, loadable protocol firmware and timestamped experiment capture. See the [team documentation](README.md), [architecture](architecture/overview.md) and [claims ledger](verification/claims.md). These features require implementation and validation before this datasheet can describe them as working hardware.

## How to test

The existing cocotb template test checks 20 + 30 = 50. Follow [development setup](development.md) and [the test guide](../test/README.md). The future emulator requires real-pin program-loading, protocol and physical-flow verification specified in the documentation.

## External hardware

The current adder demonstration needs only digital stimulus and readout. Planned protocol demonstrations require a management host, independent protocol peer and appropriate pull-ups or level translation, detailed in the [bench plan](bench/demonstrations.md). The finished board wiring and qualified rates will be documented with the implemented release.
