# Protocol requirements sheet

Purpose: before the ISA freeze, show that the standard protocol settings Jane Street names (common UART baud rates, SPI modes 0–3, I2C at 100 and 400 kHz) fit the version 0.1 instruction set, and turn every gap into an explicit, evidence-based decision.

Method: reference programs (`model/progs/protocols.py`) run on the [reference model](../verification/reference-model.md) at a 40 MHz main clock and are judged by independent peers written from the protocol definitions (`model/progs/peers.py`). Reproduce every number here with `python3 -m progs.measure` from `model/`. These are model results: pad delay, the input synchronizer offset and routed timing still have to be added before they become support claims, as [profiles](profiles.md) requires.

## Results

| Protocol (all v0.1 instructions, no protocol hardware) | Words | Result at 40 MHz | Standard target |
|---|---|---|---|
| UART TX 8N1 | 18 | Minimum bit period 16 cycles (2.50 Mbaud); every edge exactly on start + n × period | 9600 and 115200 baud: pass |
| UART RX 8N1, peer off by ±2%; start bit confirmed at its centre; framing errors dropped, marked and counted | 31 | Minimum bit period 17 cycles (2.35 Mbaud); glitches rejected; recovers after a framing error | 9600 and 115200 baud: pass |
| SPI controller, modes 0–3, full duplex | 13–15 | SCK up to 4.0 MHz; 1 MHz at 47.5% duty cycle | Modes 0, 1, 2 and 3: pass |
| I2C bus monitor (START, repeated START, STOP, data bits) | 23 | Every event classified at the minimum UM10204 timings | 100 and 400 kHz: pass |

| SPI controller, modes 0–3 | SCK period (cycles) | SCK | High time (cycles) | First sample to next byte's first sample |
|---|---|---|---|---|
| No WAIT in the bit loop | 10 | 4.000 MHz | 4 | 22 |
| WAIT 0 | 14 | 2.857 MHz | 6 | 26 |
| WAIT 13 | 40 | 1.000 MHz | 19 | 52 |
| WAIT 193 | 400 | 0.100 MHz | 199 | 412 |

| I2C bus monitor | Poll period | Shortest window it must catch | Margin |
|---|---|---|---|
| 400 kHz | 6 cycles | 24 cycles (tHIGH, tHD;STA, tSU;STO minimum) | Still correct up to a 28-cycle poll; first failure at 30 cycles |
| 100 kHz | 6 cycles | 160 cycles | Not limiting |

Integer bit periods are close enough for the UART targets: 347 cycles is 115273.8 baud (+0.064%) and 4167 cycles is 9599.2 baud (−0.008%).

## Decisions this evidence supports

1. **No multi-pin wait instruction (WAITMASK) for I2C.** A single `SAMPLE` reads SCL and SDA in the same cycle, so a three-instruction poll loop sees both pins atomically with no race. It meets 400 kHz with roughly a 4× margin. The instruction is only worth revisiting if low-speed USB (SE0 detection) becomes a goal.
2. **SPI modes are firmware.** All four modes come from one program by reordering the same four instructions (shift out, clock edge, shift in, clock edge). No mode hardware is needed.
3. **Integer bit periods suffice for the starter protocols.** A fractional anchor advance only matters for rates like low-speed USB (26.67 cycles per bit) or a clock disciplined to GPS.
4. **The static cycle checker in timing.md is worth building.** The first UART TX draft put the first scheduled edge 8 cycles after `ANCHOR NOW` while five instructions (10 cycles) ran in between, so the engine faulted `ACTION_LATE`. The hardware caught it as designed; an assembler cycle listing would catch it before run time.

## Pending

| Protocol | Key budget | What it decides |
|---|---|---|
| I2C target (address match, ACK, read data) | Drive ACK/data after SCL falls within tVD;DAT max 0.9 µs (36 cycles) at 400 kHz | Open-drain response latency |
| I2C controller | Clock stretching, arbitration, NACK path | Open-drain readback timing |
| SPI target, modes 0–3 | First MISO bit after CS; response within half an SCK period | Maximum supported target SCK |
| 1-Wire Read ROM (held-out candidate, written by a teammate after the freeze) | 480 µs reset, 60 µs slots, sample at 15 µs | Long waits through anchor advances |
| PPS / IRIG-B | 1 Hz edges, 10 ms frames, 2/5/8 ms pulse widths | Anchor arithmetic across long intervals and 32-bit rollover |
| Low-speed USB (stretch) | 26.67 cycles per bit; NRZI and bit stuffing in firmware | Fractional anchor and helper units |

I2C timing values come from the NXP UM10204 characteristics table; confirm them against Rev. 7 before quoting them in the write-up.
