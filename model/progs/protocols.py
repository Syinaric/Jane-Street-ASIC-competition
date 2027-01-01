"""Starter protocol programs for the protocol requirements sheet.

Each builder returns a list of 32-bit words for the version 0.1 ISA. Labels are
resolved by position, so the instruction list is written with explicit indices
in the comments. These are reference programs for measuring timing budgets on
the model; they are not the final firmware library.
"""
from pemu_model import isa
from progs.enc import (alu, alui, anchor_add, anchor_now, barrier, branch, gpio_oe, gpio_val, ld8,
                       ldi, loop, mark, mov, pull, pull_osr, push, push_isr, sample, sample_take,
                       sched, shift, st8, wait, waitpin)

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


FALSE_START, FRAMING_ERROR = 0xF0, 0xFE    # capture markers from uart_rx
RX_ERRORS = 0                              # data-memory byte counting framing errors


def uart_rx(period, pin=1):
    """8N1 receiver (docs/protocols/profiles.md).

    The start edge latches the anchor. The start bit is confirmed at its
    centre: if the line is high again it was a glitch, so the receiver marks
    FALSE_START and waits for the next edge. Data bits are scheduled SAMPLEs
    at their centres. The stop bit is checked at its centre: if it is low the
    byte is dropped, FRAMING_ERROR is marked, data memory byte RX_ERRORS counts
    it, and the receiver waits for the idle line before the next start.
    """
    m = 1 << pin
    return [
        ldi(2, m << 8),                          # 0 sample mask payload
        waitpin(isa.W_FALL, pin, latch=True),    # 1 start edge -> anchor
        anchor_add(period // 2),                 # 2 centre of start bit
        sched(isa.S_SAMPLE, 2, 0),               # 3
        sample_take(1),                          # 4
        alui(isa.CMP, 1, 0),                     # 5
        branch(isa.B_NZ, 23),                    # 6 high again: false start
        ldi(3, 8),                               # 7
        ldi(0, 0),                               # 8
        anchor_add(period),                      # 9 bit loop: next bit centre
        sched(isa.S_SAMPLE, 2, 0),               # 10
        sample_take(1),                          # 11
        alui(isa.SHL, 1, 7 - pin),               # 12 bit -> bit 7
        alui(isa.SHR, 0, 1),                     # 13
        alu(isa.OR, 0, 1),                       # 14
        loop(3, 9),                              # 15
        anchor_add(period),                      # 16 centre of stop bit
        sched(isa.S_SAMPLE, 2, 0),               # 17
        sample_take(1),                          # 18
        alui(isa.CMP, 1, 0),                     # 19
        branch(isa.B_Z, 25),                     # 20 stop bit low: framing error
        push(0),                                 # 21 good byte to the host
        branch(isa.B_ALWAYS, 1),                 # 22
        mark(FALSE_START),                       # 23
        branch(isa.B_ALWAYS, 1),                 # 24
        mark(FRAMING_ERROR),                     # 25
        ld8(1, 3, RX_ERRORS),                    # 26 r3 is 0 after the loop
        alui(isa.ADD, 1, 1),                     # 27
        st8(1, 3, RX_ERRORS),                    # 28
        waitpin(isa.W_HIGH, pin),                # 29 wait for the idle line
        branch(isa.B_ALWAYS, 1),                 # 30
    ]


def spi_controller(mode=0, half_wait=None, sck=0, mosi=1, miso=2, cs=3):
    """SPI controller for modes 0-3, MSB first, one byte per CS frame, full duplex.

    mode = 2*CPOL + CPHA. CPOL sets the idle clock level. With CPHA=0 the
    data bit is set up before the leading clock edge and sampled on it; with
    CPHA=1 it is shifted out on the leading edge and sampled on the trailing
    edge. Only the order of the same four instructions changes, which is the
    point: modes are firmware, not hardware. `half_wait=None` omits the WAIT
    instructions for the fastest clock.
    """
    cpol, cpha = mode >> 1, mode & 1
    k = 1 << sck
    idle, active = (k if cpol else 0), (0 if cpol else k)
    out = k | (1 << mosi) | (1 << cs)
    pad = [] if half_wait is None else [wait(half_wait)]
    tx = shift(tx=True, msb=True, tx_pin=mosi)
    rx = shift(rx=True, msb=True, rx_pin=miso)
    lead, trail = gpio_val(k, active), gpio_val(k, idle)
    body = ([tx, *pad, lead, rx, *pad, trail] if cpha == 0
            else [lead, tx, *pad, trail, rx, *pad])
    head = [
        gpio_val(out, (1 << cs) | idle),   # 0 CS high, SCK idle
        gpio_oe(out, out),                 # 1
        pull_osr(high=True),               # 2 byte into OSR[15:8]
        gpio_val(1 << cs, 0),              # 3 CS low
        ldi(3, 8),                         # 4
    ]
    tail = [loop(3, len(head)),
            gpio_val(1 << cs, 1 << cs),    # CS high
            push_isr(),                    # received byte
            branch(isa.B_ALWAYS, 2)]
    return head + body + tail


def spi_controller_mode0(half_wait=None, **pins):
    return spi_controller(0, half_wait, **pins)


def i2c_bus_monitor(scl=0, sda=1, poll_pad=0):
    """Classify I2C bus events using only version 0.1 instructions.

    Pushes 0/1 for each data bit (SDA at the SCL rising edge), 2 for START or
    repeated START and 3 for STOP. One SAMPLE reads SCL and SDA in the same
    cycle, so a change of either pin is seen atomically: while SCL is high the
    poll loop (SAMPLE, CMP, BRANCH = 6 cycles) compares both pins against
    their state at the rising edge. SCL falling means a data bit; SDA changing
    while SCL stays high means START (fell) or STOP (rose). This is the
    measurement that decides whether a multi-pin wait instruction is needed.
    `poll_pad` adds WAIT cycles inside the poll loop to measure the margin.
    """
    assert (scl, sda) == (0, 1), "bit arithmetic below assumes SCL=pin0, SDA=pin1"
    both = (1 << scl) | (1 << sda)
    pad = [wait(poll_pad - 2)] if poll_pad >= 2 else []
    RISE, POLL = 2, 4
    BIT = POLL + len(pad) + 16           # index of the data-bit handler
    AFTER_START = BIT - 2
    prog = [
        ldi(1, both),                      # expect idle bus: SCL=1, SDA=1
        branch(isa.B_ALWAYS, POLL),
        waitpin(isa.W_RISE, scl),          # RISE: SCL went high
        sample(1, both),                   # r1 = {SDA, SCL} at the rising edge
        sample(0, both),                   # POLL: r0 = {SDA, SCL} now
        *pad,
        alu(isa.CMP, 0, 1),
        branch(isa.B_Z, POLL),             # unchanged -> keep polling
        mov(2, 0),
        alui(isa.AND, 2, 1 << scl),
        branch(isa.B_Z, BIT),              # SCL low -> it was a data bit
        alui(isa.SHR, 0, sda),             # SCL high, SDA changed: 0 = START, 1 = STOP
        mov(3, 0),
        alui(isa.ADD, 0, 2),               # event code 2 or 3
        push(0),
        alui(isa.CMP, 3, 0),
        branch(isa.B_Z, AFTER_START),
        ldi(1, both),                      # after STOP the bus is idle again
        branch(isa.B_ALWAYS, POLL),
        waitpin(isa.W_LOW, scl),           # AFTER_START: SCL falls, no data bit
        branch(isa.B_ALWAYS, RISE),
        alui(isa.SHR, 1, sda),             # BIT: data bit = SDA at the rising edge
        push(1),
        branch(isa.B_ALWAYS, RISE),
    ]
    assert prog[BIT] == alui(isa.SHR, 1, sda) and prog[AFTER_START] == waitpin(isa.W_LOW, scl)
    return prog
