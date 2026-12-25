; UART receiver, 8N1, LSB first. The start edge latches the anchor; every
; data bit is a scheduled SAMPLE at its exact centre.
.equ CLOCK_HZ, 40000000
.equ BAUD, 115200
.equ PERIOD, (CLOCK_HZ + BAUD // 2) // BAUD
.equ RX, 1
.config wait_limit=0

        ldi       r2, (1<<RX) << 8      ; SAMPLE payload: mask = RX pin
start:  waitpin.fall RX, latch          ; start edge -> anchor
        anchor.add PERIOD // 2          ; centre of the start bit
        ldi       r3, 8
        ldi       r0, 0
bit:    anchor.add PERIOD               ; centre of the next bit
        sched.sample r2, 0
        sample.take r1
        shl       r1, 7 - RX            ; bit -> bit 7
        shr       r0, 1
        or        r0, r1
        loop      r3, bit
        push      r0                    ; byte to the host
        waitpin.high RX                 ; stop bit / idle
        b         start
