# Execution and instruction contract version 0.1

This document specifies the machine to implement. Encoding and semantics are team decisions. First validate that UART, SPI and I2C programs fit their timing and memory budgets in the model. Record any resulting ISA revision before RTL integration.

An instruction is 32 bits. Bits 31 through 27 are opcode, 26 through 25 are rd, 24 through 23 are ra, 22 through 16 are options, and 15 through 0 are imm. There are four 16-bit registers. A register pair is R0 as low/R1 as high, or R2 as low/R3 as high. Pair operations require rd equal to 0 or 2.

PC is an 8-bit instruction index. Program length is 1 through 256 words and is stored separately. PC arithmetic is checked before narrowing. A branch to an address outside the loaded image or fallthrough beyond its last word faults. Every word is decoded. Reserved opcodes, nonzero unused fields and unsupported option combinations fault before side effects.

Synchronous instruction memory supplies the word fetched in FETCH. EXEC commits on the following edge. With RUN accepted on edge k, the first fetch is k+1 and first normal commit is k+2. Subsequent ordinary commits are k+4, k+6 and so on. Branches take the same two cycles. Blocking EXEC states observe their condition every main-clock edge and commit once. The next fetch occurs one edge after that commit.

| Opcode | Name | Defined effect |
|---|---|---|
| 0 | HALT | Stop engine, release owned outputs and cancel its pending actions |
| 1 | LDI | R[rd] = imm |
| 2 | MOV | Transfer between a general register and a shifter, or between general registers |
| 3 | ALU | Update R[rd] or comparison flags using R[ra] or imm |
| 4 | LD8 | R[rd] = zero-extended device byte at address R[ra] + imm |
| 5 | ST8 | Store R[rd] low byte at device address R[ra] + imm |
| 6 | GPIO | Apply masked value or output-enable update immediately |
| 7 | SAMPLE | Read synchronized pins or consume the scheduled sample result |
| 8 | SHIFT | Move one bit through selected input/output shifters |
| 9 | BRANCH | Set PC to imm when selected condition holds |
| 10 | LOOP | If R[rd] is nonzero, decrement it and branch if the new value is nonzero |
| 11 | PULL | Take one TX byte into R[rd] or the output shifter |
| 12 | PUSH | Append low byte of R[rd] or input shifter to RX queue |
| 13 | WAIT | Wait imm additional main-clock cycles after entering EXEC |
| 14 | WAITPIN | Wait for selected synchronized pin level or edge, with timeout |
| 15 | TIME | Read the current 32-bit time into the selected register pair |
| 16 | ANCHOR | Set or advance the engine's 32-bit time anchor |
| 17 | SCHED | Queue a timed DRIVE, RELEASE or SAMPLE at anchor + imm |
| 18 | EVENT | Post, observe or consume one of two inter-engine event flags |
| 19 | BARRIER | Wait until this engine's pending action queue is empty |
| 20 | MARK | Emit an 8-bit experiment marker into capture |
| 21 through 31 | Reserved | Illegal instruction fault |

Option fields are assigned as follows. All fields not mentioned are zero. The assembler validates the same rules before encoding.

| Instruction | Options and operands |
|---|---|
| HALT | All fields zero |
| LDI | rd and imm used |
| MOV | options[1:0]=0 copies R[ra] to R[rd]; =1 copies R[ra] to OSR with rd=0; =2 copies ISR to R[rd] with ra=0; =3 copies OSR to R[rd] with ra=0 |
| ALU | options[3:0] = ADD, SUB, CMP, AND, OR, XOR, ANDN, SHL, SHR, ASR, ROL, ROR, BREV, BSWAP, POPC, CLZ as 0..15 (the `alu.sv` opcode map). options[6] selects imm instead of R[ra]. When immediate, ra=0. options[5:4] are zero. Shifts and rotates use low four operand bits. BREV, BSWAP, POPC and CLZ use only R[rd]: ra=0, imm=0 and options[6]=0 |
| LD8/ST8 | rd, ra and imm used. Unsigned sum must be below 64 |
| GPIO | options[0]=0 updates value, =1 updates enable. imm high byte is mask and low byte value. rd=ra=0 |
| SAMPLE | options[0]=0 reads pins with mask imm[7:0]. =1 consumes scheduled sample into R[rd], imm=0. ra=0 |
| SHIFT | options[0]=TX, [1]=RX, [2]=MSB-first. In normal mode at least TX or RX is set. options[6]=1 is a separate shifter-clear operation and requires every other field zero. imm[2:0] is TX pin and imm[5:3] RX pin. rd=ra=0 |
| BRANCH | options[2:0] = ALWAYS, Z, NZ, LT, GE, PIN1, PIN0, EVENT as 0..7. PIN uses imm[10:8] as pin index, with ra=0. EVENT uses imm[8]. Target is imm[7:0]. Other target high bits zero |
| LOOP | rd and imm[7:0] target used |
| PULL/PUSH | options[0] selects shifter instead of register. imm=0 and ra=0. Register mode uses rd. Shifter mode requires rd=0. PULL options[2]=1 places the byte in OSR[15:8], clearing OSR[7:0]; otherwise PULL zero-extends the byte. This option is illegal for PUSH or register mode |
| WAIT | imm used. Zero performs no extra wait |
| WAITPIN | options[1:0]=LOW, HIGH, RISE, FALL. options[2] latches match time into anchor. imm[2:0] pin index. Timeout uses engine WAIT_LIMIT configuration |
| TIME | rd selects even pair, all other fields zero |
| ANCHOR | options[1:0]=NOW, ADD_IMM, FROM_PAIR. NOW has all operands zero. ADD_IMM adds imm modulo 2^32. FROM_PAIR uses even rd, imm=0 |
| SCHED | options[1:0]=DRIVE, RELEASE, SAMPLE as 0..2. R[rd] high byte supplies mask, low byte DRIVE value. imm is unsigned deadline offset. ra=0 |
| EVENT | options[1:0]=POST, OBSERVE, TAKE. imm[0] selects flag. OBSERVE returns 0/1 in R[rd]. POST/TAKE use rd=0 |
| BARRIER | All fields zero |
| MARK | imm[7:0] tag. Other fields zero |

ADD/SUB wrap at 16 bits. ALU updates Z from the 16-bit result. CMP leaves rd unchanged and sets Z for equality and LT for unsigned less-than. Other ALU operations clear LT. Logical shifts zero-fill; ASR copies bit 15. ANDN is R[rd] & ~operand. BREV mirrors all 16 bits, BSWAP swaps the two bytes, POPC counts set bits (so bit 0 of the result is odd parity), and CLZ counts leading zeros (16 for zero). The engine keeps only Z and LT; carry, negative and overflow are internal to the ALU. MOV, loads, sampling and queue transfers do not alter flags.

SHIFT samples the pre-edge synchronized input and uses the pre-edge output shifter bit. TX uses OSR[15] in MSB-first mode and shifts OSR left, or OSR[0] in LSB-first mode and shifts OSR right, with zero fill. It updates the chosen pin's value through pin control. RX in MSB-first mode shifts ISR left and inserts at bit 0. RX in LSB-first mode shifts ISR right and inserts at bit 15. After eight LSB-first samples, shift ISR right by eight through MOV/ALU before a low-byte PUSH. Firmware initializes shifters before each transaction. SHIFT options[6]=1 clears ISR and OSR, requires all other fields zero and performs no pin operation. Duplex performs both atomically. The shift register is loaded by PULL and its low byte is available to PUSH. A firmware sequence with a defined PULL byte and shift direction determines wire bit order.

WAITPIN RISE/FALL arms from the current sample on its first EXEC edge and accepts a subsequent transition. It does not accept an already-high input as a rising edge. HIGH/LOW may succeed immediately. A nonzero WAIT_LIMIT counts unmatched EXEC observations, with matching taking priority on the last allowed observation. Zero disables this timeout for deliberately indefinite waits. Fault injection programs must document indefinite waits.

PULL/PUSH wait on empty/full respectively. They perform exactly one transfer when ready. EVENT flags are sticky one-bit tokens. Two posts before a take coalesce. A simultaneous post and take leaves the flag set, preserving the new post. Applications requiring counted events use host-visible data queues.

A scheduled SAMPLE deposits into a separate sample-result latch. SAMPLE options[0]=1 waits until valid, returns the masked byte and consumes it. Issuing another scheduled SAMPLE while one is pending or unread faults. This avoids asynchronous writes into general registers.

HALT, faults and host STOP all release outputs. A firmware program that needs a driven idle state waits in a running loop. [Timing and queue behavior](timing.md) supply the admission and cancellation rules.

Future code generation should use one encoding manifest for assembler constants, decoder constants and instruction tables. The independent model and protocol peers should implement behavior from this contract without importing the RTL's execution logic. [RP2040 instruction reference](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf)
