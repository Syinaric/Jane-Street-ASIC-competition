# Programming the engines

This is the manual for writing protocol firmware. It is written so someone who did not design the instruction set can add a new protocol using only this page, [the ISA](../architecture/isa.md) and the tools in `tools/`.

## Quick start

```
cd tools
python3 -m pemu_asm ../firmware/uart_tx.pasm -o /tmp/uart_tx
```

This writes three files and prints the timing report:

| File | Contents |
|---|---|
| `uart_tx.hex` | One 32-bit instruction per line, for the host loader |
| `uart_tx.lst` | Address, word, cycles and source for every instruction, plus the timing report |
| `uart_tx.json` | Image words, CRC32, entry point, `.config` values and the source line of every word |

The command fails (exit code 1) on any assembly error or timing **FAIL**.

## Source format

```
; comments start with ';' or '#'
.equ PERIOD, 40000000 // 115200   ; constants: + - * // << >> | & ^ ~ ( )
.config own=0x01, open_drain=0, wait_limit=1000
.entry start                      ; default: address 0
start:  gpio.oe   1<<0, 1<<0      ; label, mnemonic, operands
```

Registers are `r0`–`r3` (16 bits). Pins are numbered 0–7. Numbers can be decimal, `0x…` or `0b…`. Every instruction is one word; the program holds at most 256 words (or `--max-words N` if the build uses a smaller memory).

`.config` records the host settings the program expects: `own` (pins this engine drives), `open_drain` (pins driven only low and released for high) and `wait_limit` (WAITPIN timeout, 0 = none). The host loader applies them with `CONFIG` before `START`.

## Instructions and cycles

Every instruction commits 2 cycles after the previous one, except where noted. At 40 MHz a cycle is 25 ns. A `+` means the instruction can wait longer.

| Syntax | Cycles | Does |
|---|---|---|
| `halt` | 2 | Stop, release pins, cancel scheduled actions |
| `ldi rD, imm` | 2 | rD = imm (−32768..65535) |
| `mov rD, rA` / `mov osr, rA` / `mov rD, isr` / `mov rD, osr` | 2 | Register and shift-register moves |
| `add` `sub` `cmp` `and` `or` `xor` `andn` `shl` `shr` `asr` `rol` `ror` `rD, rA` or `rD, imm` | 2 | 16-bit ALU; shifts and rotates use the low 4 bits; `andn` clears the operand's bits; `cmp` sets Z and LT only |
| `brev rD` / `bswap rD` / `popc rD` / `clz rD` | 2 | Reverse bits, swap bytes, count set bits (bit 0 = odd parity), count leading zeros |
| `ld8 rD, rA, off` / `st8 rS, rA, off` | 2 | Data memory byte at rA + off (0..63) |
| `gpio.out mask, value` / `gpio.oe mask, value` | 2 | Set output values or output enables of owned pins |
| `sample rD, mask` | 2 | rD = pins & mask, now |
| `sample.take rD` | 2+ | Wait for the scheduled sample, then rD = its value |
| `shift tx=P`, `shift rx=P`, `shift tx=P, rx=Q`, add `, msb` for MSB first | 2 | One bit out of OSR to pin P and/or into ISR from pin Q |
| `shift.clear` | 2 | ISR = OSR = 0 |
| `b label`, `b.z`, `b.nz`, `b.lt`, `b.ge label` | 2 | Branch, always or on flags |
| `b.pin1 P, label` / `b.pin0 P, label` / `b.event F, label` | 2 | Branch on a pin level or an event flag |
| `loop rD, label` | 2 | If rD ≠ 0: rD −= 1, branch while the result ≠ 0 |
| `pull rD` / `pull osr` / `pull osr_hi` | 2+ | Next byte from the host (waits if none) |
| `push rD` / `push isr` | 2+ | Low byte to the host (waits if full) |
| `wait n` | 2 + n | Exactly n extra cycles |
| `waitpin.low` `.high` `.rise` `.fall P` (add `, latch`) | 2+ | Wait for a pin level or edge; `latch` sets the anchor to that cycle |
| `time rD` | 2 | {rD+1, rD} = current 32-bit time (rD = r0 or r2) |
| `anchor.now` / `anchor.add n` / `anchor.pair rD` | 2 | Set or advance the timing anchor |
| `sched.drive rD, off` / `sched.release rD, off` / `sched.sample rD, off` | 2+ | At exactly anchor + off: drive, release or sample the pins in rD's high byte (rD's low byte = drive values). Waits only if two actions are already queued |
| `event.post F` / `event.observe rD, F` / `event.take F` | 2 / 2 / 2+ | Signal the other engine with flag 0 or 1 |
| `barrier` | 2+ | Wait until every scheduled action has fired |
| `mark tag` | 2 | Write an 8-bit marker into the capture trace |

## Exact timing: anchors and scheduled actions

Instruction timing is fixed, but the precise way to place an edge is to **schedule** it. `anchor.now` (or `waitpin…, latch`) records the current cycle; `sched.drive r1, 16` then changes the pins at exactly anchor + 16, however long the instructions in between take. `anchor.add PERIOD` moves the anchor forward one bit, so a bit loop produces edges exactly `PERIOD` cycles apart. Every scheduled edge happens on its cycle or the engine stops with a fault: it is never silently late.

Two rules apply:

1. A `sched` must commit at least **4 cycles before** its deadline.
2. A loop that schedules one edge per pass must take **no longer than the anchor advance** per pass.

## The timing checker

The assembler checks both rules before you run anything:

```
timing OK       sched.drive at 11 (line 22): lead 6 cycles (>= 4) on the first path from the anchor at 6
timing OK       loop 7..14 (line 18-25): one pass takes 16 cycles <= anchor advance 347; keeps up indefinitely
timing UNPROVEN loop 5..11 (line 14-20): fixed cost 14 <= anchor advance 347, but sample.take can add time
timing FAIL     sched.drive at 11 (line 22): lead -2 cycles after the anchor at 6; needs >= 4. Increase the offset by 6 ...
```

- **OK** means the rule is proven for that path.
- **FAIL** means it is broken on every run; the build stops.
- **UNPROVEN** means part of the path waits on an input, so the checker reports what it knows instead of guessing. An unknown wait is never counted as zero.

The checker's loop rule agrees with the reference model: for the UART transmitter it reports FAIL for bit periods of 15 cycles or less and OK from 16, exactly where the model starts and stops faulting (`tools/tests/test_assembler.py`).

## Writing a new protocol

1. Write down every edge: which pin, which level, at what time relative to an event you can wait for or a cycle you can anchor to.
2. Pick pins and fill in `.config own=…` (and `open_drain=…` for shared lines such as I2C or 1-Wire).
3. For edges that must be exact, anchor once, then `sched.drive` each edge with `anchor.add` between bits. For reading, either `sample` in the program or `sched.sample` at the bit centre followed by `sample.take`.
4. Move data through `pull` and `push`; the host fills and empties the queues.
5. Assemble, fix any FAIL, then run the image on the reference model (`model/`) against a peer written from the protocol's own specification before trying hardware.

## Examples (`firmware/`)

| Program | Shows |
|---|---|
| `uart_tx.pasm` | Scheduled edges, exact bit periods, stop-bit hold |
| `uart_rx.pasm` | Latching the anchor on a start edge, scheduled samples at bit centres |
| `spi_mode0.pasm` | Immediate pin control at 10 cycles per bit (4 MHz) |
| `i2c_monitor.pasm` | Watching two pins at once with one `sample` |

SPI modes 1–3 use the same four bit-loop instructions in a different order. With CPHA = 0: `shift tx`, leading clock edge, `shift rx`, trailing edge. With CPHA = 1: leading edge, `shift tx`, trailing edge, `shift rx`. CPOL only changes which `gpio.out` value is the idle level.
