# Early area estimate

**Question:** do two engines fit in 8×4 Tiny Tapeout tiles on IHP SG13G2, and what has to give if they do not?

**Method:** Yosys synthesis of the real RTL (`pemu_engine` with the units from #2) mapped to the IHP SG13G2 standard-cell library (typical corner), reported as total cell area. These are pre-placement numbers: hardening adds buffers, clock tree and routing room. Rerun with `tools/area/estimate.sh [program_words]`.

**Budget:** an IHP 1×1 tile is about 202 × 155 µm and a 2×2 about 420 × 314 µm, so 8×4 is roughly 1.7 × 0.63 mm, about 1.09 mm² (1,090,000 µm²). As a planning rule we aim to keep cell area below about 60% of that, around 650,000 µm², to leave room for routing and buffers.

## One engine

| Part | Flip-flops | Cell area (µm²) |
|---|---|---|
| Engine core: registers, 64-byte data memory, control, faults | 797 | 86,800 |
| Timing unit (`sched_unit`) | 136 | 13,100 |
| TX and RX FIFOs (16 bytes each) | 282 | 22,400 |
| Wait unit | 93 | 9,800 |
| ALU (16 operations) | 0 | 8,000 |
| Decoder | 0 | 1,000 |
| **Total, flattened** | **1,307** | **136,300** |

The program memory is outside the engine and dominates everything else:

| Program memory per engine (flip-flops) | Cell area (µm²) |
|---|---|
| 256 words (the ISA maximum) | 658,400 |
| 64 words | 166,000 |
| 32 words | 84,000 |
| 16 words | 42,900 |

## Two engines

Management and host SPI are not written yet; 40,000 µm² is a placeholder.

| Configuration | Cell area (µm²) | Share of 8×4 |
|---|---|---|
| 256-word programs | about 1,630,000 | about 150%: does not fit |
| 64-word programs | about 645,000 | about 59%: at the limit |
| **32-word programs** | **about 480,000** | **about 44%** |
| 32-word programs, 16-byte data memory | about 406,000 | about 37% |

## Recommendation

**Use 32-word program memory per engine.** Every example program fits with room to spare: UART TX 18 words, UART RX 15, SPI mode 0 13, I2C monitor 23. The ISA still addresses 256 words, so a later chip could have more; the assembler already rejects images larger than the memory (`max_words`), and `prog_len` reports the actual size.

If hardening is still tight, the next savings in order of cost to the design:

| Change | Saves per engine (µm²) | Cost |
|---|---|---|
| Shared timebase instead of a counter in each `sched_unit` | small, about 2,500 | None: needed for two engines anyway |
| FIFOs 16 → 8 bytes | 10,600 | Host refills more often |
| Data memory 64 → 16 bytes | 37,000 | Fewer lookup tables in firmware; changes DATA_RANGE |
| Wait unit counters 32 → 16 bits | a few thousand | WAIT n and timeouts limited to 65,535 cycles, already the immediate's range |

## Decision needed

Program memory size: 32 words per engine is the proposal.
