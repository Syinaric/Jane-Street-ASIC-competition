; UART transmitter, 8N1, LSB first.
; Every edge is a scheduled DRIVE, so each bit lasts exactly PERIOD cycles
; no matter how long the instructions in between take.
.equ CLOCK_HZ, 40000000
.equ BAUD, 115200
.equ PERIOD, (CLOCK_HZ + BAUD // 2) // BAUD   ; 347 cycles (+0.064%)
.equ TX, 0                                    ; protocol pin
.equ LEAD, 16                                 ; anchor -> first edge
.config own=1<<TX

        gpio.out  1<<TX, 1<<TX          ; idle high
        gpio.oe   1<<TX, 1<<TX
next:   pull      r0                    ; wait for a byte from the host
        shl       r0, 1                 ; start bit (0) in bit 0
        or        r0, 0x200             ; stop bit (1) in bit 9
        ldi       r3, 10                ; ten bits per frame
        anchor.now
bit:    mov       r1, r0
        and       r1, 1
        shl       r1, TX                ; bit -> pin position
        or        r1, (1<<TX) << 8      ; payload = {mask, value}
        sched.drive r1, LEAD            ; edge at anchor + LEAD
        anchor.add PERIOD
        shr       r0, 1
        loop      r3, bit
        barrier                         ; stop bit has started
        wait      PERIOD                ; hold it at least one bit
        b         next
