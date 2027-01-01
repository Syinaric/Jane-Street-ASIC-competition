; UART receiver, 8N1, LSB first (docs/protocols/profiles.md).
;
; The start edge latches the anchor, and every bit is sampled at its centre
; by a scheduled SAMPLE, so timing comes from the timing unit, not from
; instruction counts.
;   - Start bit confirmed at its centre: if the line is high again it was a
;     glitch (FALSE_START marker), and the receiver waits for the next edge.
;   - Stop bit checked at its centre: if it is low the byte is dropped, the
;     FRAMING_ERROR marker is recorded, data memory byte ERRORS counts it, and
;     the receiver waits for the idle line before looking for a start.
; Good bytes go to the host RX queue.
.equ CLOCK_HZ, 40000000
.equ BAUD, 115200
.equ PERIOD, (CLOCK_HZ + BAUD // 2) // BAUD
.equ RX, 1
.equ FALSE_START, 0xF0                  ; capture markers
.equ FRAMING_ERROR, 0xFE
.equ ERRORS, 0                          ; data memory: framing error count
.config wait_limit=0
        ldi       r2, (1<<RX) << 8      ; SAMPLE payload: mask = RX pin
start:  waitpin.fall RX, latch          ; start edge -> anchor
        anchor.add PERIOD // 2          ; centre of the start bit
        sched.sample r2, 0
        sample.take r1
        cmp       r1, 0
        b.nz      false_start           ; high again: a glitch, not a start
        ldi       r3, 8
        ldi       r0, 0
bit:    anchor.add PERIOD               ; centre of the next bit
        sched.sample r2, 0
        sample.take r1
        shl       r1, 7 - RX            ; bit -> bit 7
        shr       r0, 1
        or        r0, r1
        loop      r3, bit
        anchor.add PERIOD               ; centre of the stop bit
        sched.sample r2, 0
        sample.take r1
        cmp       r1, 0
        b.z       framing               ; stop bit low
        push      r0                    ; good byte to the host
        b         start
false_start:
        mark      FALSE_START
        b         start
framing:
        mark      FRAMING_ERROR
        ld8       r1, r3, ERRORS        ; r3 is 0 after the loop
        add       r1, 1
        st8       r1, r3, ERRORS
        waitpin.high RX                 ; wait for the idle line
        b         start
