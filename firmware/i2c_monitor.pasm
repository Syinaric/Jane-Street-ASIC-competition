; I2C bus monitor: pushes 0/1 per data bit, 2 for START or repeated START,
; 3 for STOP. One SAMPLE reads SCL and SDA in the same cycle, so the 6-cycle
; poll loop sees both pins at once: about 4x faster than the shortest
; 400 kHz window (24 cycles). No dedicated I2C hardware is involved.
.equ SCL, 0
.equ SDA, 1
.equ BOTH, (1<<SCL) | (1<<SDA)

        ldi       r1, BOTH              ; expect an idle bus
        b         poll
rise:   waitpin.rise SCL
        sample    r1, BOTH              ; {SDA, SCL} at the rising edge
poll:   sample    r0, BOTH
        cmp       r0, r1
        b.z       poll                  ; nothing changed
        mov       r2, r0
        and       r2, 1<<SCL
        b.z       bit                   ; SCL fell: it was a data bit
        shr       r0, SDA               ; SDA changed while SCL high
        mov       r3, r0                ; 0 = START, 1 = STOP
        add       r0, 2
        push      r0
        cmp       r3, 0
        b.z       started
        ldi       r1, BOTH              ; after STOP the bus is idle
        b         poll
started: waitpin.low SCL                ; START: SCL falls, no data bit
        b         rise
bit:    shr       r1, SDA               ; data bit = SDA at the rising edge
        push      r1
        b         rise
