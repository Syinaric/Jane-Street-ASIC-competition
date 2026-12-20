# Protocol requirements sheet

Purpose: check, before the ISA freeze, that each starter protocol fits the version 0.1 instruction set in program size and timing, and turn every gap into an explicit decision. Results below come from reference programs (`model/progs/protocols.py`) run on the [reference model](../verification/reference-model.md) against independent peers (`model/progs/peers.py`), at a 40 MHz main clock. Reproduce with `python3 -m progs.measure` from `model/`.

These are model results. Pad delay, the input synchronizer offset and routed timing still have to be added before they become support claims, as [profiles](profiles.md) requires.

## Measured

| Program | Words | Minimum bit period (cycles) | Max rate at 40 MHz | Target | Result |
|---|---|---|---|---|---|
| UART TX 8N1 | 18 | 16 | 2.50 Mbaud | 9600 / 115200 | Pass, every edge exactly on start + n × period |
| UART RX 8N1, peer at ±2% | 15 | 17 | 2.35 Mbaud | 9600 / 115200 | Pass at both rates and all three peer rates |

| SPI mode 0 controller, MSB first, full duplex | Words | SCK period (cycles) | SCK | High time (cycles) | First rise to next byte's first rise |
|---|---|---|---|---|---|
| No WAIT in bit loop | 13 | 10 | 4.000 MHz | 4 (40%) | 22 |
| WAIT 13 | 15 | 40 | 1.000 MHz | 19 (47.5%) | 52 |
| WAIT 193 | 15 | 400 | 0.100 MHz | 199 (49.8%) | 412 |

Integer bit periods are close enough for the UART targets: 347 cycles is 115273.8 baud (+0.064%) and 4167 cycles is 9599.2 baud (−0.008%).

## Findings

1. **UART and SPI controller fit v0.1 with large margin.** The 115200 baud target uses a 347-cycle bit against a 16-17 cycle minimum. The 1 MHz SPI target is reached with a near-50% duty cycle.
2. **The SCHED lead budget is easy to get wrong in firmware.** The first UART TX draft put the first scheduled edge 8 cycles after `ANCHOR NOW`, but five instructions (10 cycles) ran in between, so the engine faulted `ACTION_LATE`. The hardware caught it as designed. The assembler's cycle-cost listing (timing.md's static checker) should flag this before run time.
3. **SPI duty cycle is slightly asymmetric** because the bit loop's extra instructions sit in the low phase. Below about 4 MHz a WAIT in each half evens it out.
4. **Per-byte overhead for SPI is 12 cycles** (CS toggle, PUSH, branch, PULL, loop setup). That's acceptable, but back-to-back multi-byte transfers without toggling CS would be a better program for throughput.

## Pending (next programs to write in the model)

| Protocol | Key budget to check | ISA question it decides |
|---|---|---|
| I2C target, 100 / 400 kHz | Detect START/STOP (SDA changing while SCL high) within SCL high time, minimum 4.0 µs / 0.6 µs (160 / 24 cycles); drive ACK and data after SCL falls within tVD;DAT, maximum 3.45 µs / 0.9 µs (138 / 36 cycles). Values from NXP UM10204; confirm against Rev. 7 tables | Is a polling loop (BRANCH PIN ×2 + BRANCH, 6 cycles per check) enough at 400 kHz, or is a multi-pin wait (WAITMASK) needed? |
| I2C controller, 100 / 400 kHz | Clock stretching detection, repeated START, NACK path | Open-drain behaviour and release timing |
| SPI target mode 0 | First MISO bit after CS, response within half an SCK period | Maximum supported target SCK |
| 1-Wire Read ROM (held-out candidate) | 480 µs reset, 60 µs slots, sample at 15 µs | Long waits through anchor advances |
| PPS / IRIG-B | Capture of a 1 Hz edge, 10 ms frames, 2/5/8 ms pulse widths | Anchor arithmetic across long intervals and 32-bit rollover |
| Low-speed USB (stretch) | 1.5 Mbit/s = 26.67 cycles per bit; NRZI and bit stuffing in firmware | Fractional anchor advance and helper units |
