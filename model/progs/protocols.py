"""Starter protocol programs for the protocol requirements sheet.

Each builder returns a list of 32-bit words for the version 0.1 ISA. Labels are
resolved by position, so the instruction list is written with explicit indices
in the comments. These are reference programs for measuring timing budgets on
the model; they are not the final firmware library.
"""
from pemu_model import isa
from progs.enc import (alu, alui, anchor_add, anchor_now, barrier, branch, gpio_oe, gpio_val, ldi, loop, mov,
                       pull, pull_osr, push, push_isr, sample_take, sched, shift, wait, waitpin)

SCHED_LEAD = 16  # anchor -> first scheduled edge; 5 instructions (10 cycles) run in between, plus the 4-cycle minimum lead


def uart_tx(period, pin=0):
    """8N1 transmitter, LSB first. Every edge is a scheduled DRIVE, so bit
    periods are exact multiples of `period` cycles regardless of instruction cost."""
    m = 1 << pin
    return [
        gpio_val(m, m),                    # 0 idle high
        gpio_oe(m, m),                     # 1
        pull(0),                           # 2 wait for a byte
        alui(isa.SHL, 0, 1),               # 3 start bit (0) in bit 0
        alui(isa.OR, 0, 0x200),            # 4 stop bit (1) in bit 9
        ldi(3, 10),                        # 5 ten bits per frame
        anchor_now(),                      # 6
        mov(1, 0),                         # 7 bit loop
        alui(isa.AND, 1, 1),               # 8
        alui(isa.SHL, 1, pin),             # 9 bit -> pin position
        alui(isa.OR, 1, m << 8),           # 10 payload = mask | value
        sched(isa.S_DRIVE, 1, SCHED_LEAD), # 11 drive at anchor + lead
        anchor_add(period),                # 12
        alui(isa.SHR, 0, 1),               # 13
        loop(3, 7),                        # 14
        barrier(),                         # 15 stop bit has started
        wait(period),                      # 16 hold stop bit at least one period
        branch(isa.B_ALWAYS, 2),           # 17
    ]


def uart_rx(period, pin=1):
    """8N1 receiver: start edge latches the anchor, each data bit is a
    scheduled SAMPLE at its bit centre, byte pushed to the host RX queue."""
    m = 1 << pin
    return [
        ldi(2, m << 8),                          # 0 sample mask payload
        waitpin(isa.W_FALL, pin, latch=True),    # 1 start edge -> anchor
        anchor_add(period // 2),                 # 2 centre of start bit
        ldi(3, 8),                               # 3
        ldi(0, 0),                               # 4
        anchor_add(period),                      # 5 bit loop: next bit centre
        sched(isa.S_SAMPLE, 2, 0),               # 6
        sample_take(1),                          # 7
        alui(isa.SHL, 1, 7 - pin),               # 8 bit -> bit 7
        alui(isa.SHR, 0, 1),                     # 9
        alu(isa.OR, 0, 1),                       # 10
        loop(3, 5),                              # 11
        push(0),                                 # 12
        waitpin(isa.W_HIGH, pin),                # 13 stop bit / idle
        branch(isa.B_ALWAYS, 1),                 # 14
    ]


def spi_controller_mode0(half_wait=None, sck=0, mosi=1, miso=2, cs=3):
    """Mode 0 (CPOL=0, CPHA=0), MSB first, one byte per CS frame, full duplex.
    `half_wait=None` omits the WAIT instructions for the fastest clock."""
    out = (1 << sck) | (1 << mosi) | (1 << cs)
    pad = [] if half_wait is None else [wait(half_wait)]
    body = [shift(tx=True, msb=True, tx_pin=mosi), *pad,
            gpio_val(1 << sck, 1 << sck),
            shift(rx=True, msb=True, rx_pin=miso), *pad,
            gpio_val(1 << sck, 0)]
    head = [
        gpio_val(out, 1 << cs),            # 0 CS high, SCK low
        gpio_oe(out, out),                 # 1
        pull_osr(high=True),               # 2 byte into OSR[15:8]
        gpio_val(1 << cs, 0),              # 3 CS low
        ldi(3, 8),                         # 4
    ]
    loop_start = len(head)
    tail = [loop(3, loop_start),
            gpio_val(1 << cs, 1 << cs),    # CS high
            push_isr(),                    # received byte
            branch(isa.B_ALWAYS, 2)]
    return head + body + tail
