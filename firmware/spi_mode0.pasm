; SPI controller, mode 0 (CPOL=0, CPHA=0), MSB first, full duplex,
; one byte per chip-select frame. Fastest clock: 10 cycles per bit (4 MHz).
; Other modes reorder the same four bit-loop instructions (see the manual).
.equ SCK, 0
.equ MOSI, 1
.equ MISO, 2
.equ CS, 3
.equ OUTS, (1<<SCK) | (1<<MOSI) | (1<<CS)
.config own=OUTS

        gpio.out  OUTS, 1<<CS           ; CS high, SCK low
        gpio.oe   OUTS, OUTS
byte:   pull      osr_hi                ; next byte into OSR[15:8]
        gpio.out  1<<CS, 0              ; select
        ldi       r3, 8
bit:    shift     tx=MOSI, msb          ; set up data
        gpio.out  1<<SCK, 1<<SCK        ; leading edge: target samples
        shift     rx=MISO, msb          ; we sample
        gpio.out  1<<SCK, 0             ; trailing edge: target shifts
        loop      r3, bit
        gpio.out  1<<CS, 1<<CS          ; deselect
        push      isr                   ; received byte to the host
        b         byte
