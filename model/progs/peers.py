"""Independent protocol peers, written from the protocol definitions rather than
from the engine programs, used to judge the programs on the model."""


def level(rec, pin):
    """Resolved wire level with an external pull-up."""
    return (rec.uio_out >> pin & 1) if (rec.uio_oe >> pin & 1) else 1


def uart_decode(trace, pin, period):
    """Decode 8N1 frames from an output trace.

    Each falling edge on an idle line starts a frame; bits are read at their
    centres (start + (1.5 + n) * period). Returns (bytes, frame start times).
    Raises AssertionError on a missing stop bit.
    """
    levels = {r.time: level(r, pin) for r in trace}
    last = trace[-1].time
    data, starts = [], []
    t, prev = trace[0].time, 1
    while t <= last:
        cur = levels[t]
        if prev == 1 and cur == 0 and t + 10 * period <= last:
            byte = sum(levels[int(t + (1.5 + b) * period)] << b for b in range(8))
            if levels[int(t + 9.5 * period)] != 1:
                raise AssertionError(f"framing error in frame starting at {t}")
            data.append(byte)
            starts.append(t)
            t += int(9.5 * period)              # resume inside the stop bit
            prev = 1
            continue
        prev = cur
        t += 1
    return data, starts


def uart_waveform(data, period, start=50, gap=0, bad_stop=(), glitches=()):
    """Return pin_fn(t) -> level for a transmitter with a (possibly fractional)
    bit period, used to test the receiver including baud mismatch.

    bad_stop: indices of frames sent with a low stop bit (framing error).
    glitches: (time, width) low pulses on the idle line (false starts).
    """
    frames = []
    t = start
    for i, byte in enumerate(data):
        bits = [0] + [(byte >> b) & 1 for b in range(8)] + [0 if i in bad_stop else 1]
        frames.append((t, bits))
        t += 10 * period + gap

    def fn(now):
        for t0, bits in frames:
            if t0 <= now < t0 + 10 * period:
                return bits[int((now - t0) // period)]
        if any(g <= now < g + w for g, w in glitches):
            return 0
        return 1
    return fn


class SpiTarget:
    """SPI target for modes 0-3, written from the mode definitions.

    CPHA=0: first MISO bit valid when CS falls, MOSI sampled on each leading
    edge, next MISO bit shifted out on each trailing edge.
    CPHA=1: MISO bit shifted out on each leading edge, MOSI sampled on each
    trailing edge. The leading edge leaves the CPOL idle level.
    """

    def __init__(self, system, responses, mode=0, sck=0, mosi=1, miso=2, cs=3):
        self.s, self.responses = system, list(responses)
        self.cpol, self.cpha = mode >> 1, mode & 1
        self.sck, self.mosi, self.miso, self.cs = sck, mosi, miso, cs
        self.prev_sck, self.prev_cs = self.cpol, 1
        self.out_byte, self.out_bits, self.rx, self.received = 0, 0, 0, []
        self.miso_level = 1
        self.sample_times = []

    def _shift_out(self):
        self.miso_level = self.out_byte >> 7 & 1
        self.out_byte = (self.out_byte << 1) & 0xFF

    def __call__(self, now):
        if self.s.trace:
            r = self.s.trace[-1]
            sck, cs, mosi = level(r, self.sck), level(r, self.cs), level(r, self.mosi)
            leading = cs == 0 and self.prev_sck == self.cpol and sck != self.cpol
            trailing = cs == 0 and self.prev_sck != self.cpol and sck == self.cpol
            if self.prev_cs == 1 and cs == 0:
                self.out_byte = self.responses.pop(0) if self.responses else 0
                self.rx = 0
                if self.cpha == 0:
                    self._shift_out()
            sample_edge, shift_edge = (leading, trailing) if self.cpha == 0 else (trailing, leading)
            if sample_edge:
                self.rx = (self.rx << 1) | mosi
                self.sample_times.append(r.time)
            if shift_edge:
                self._shift_out()
            if self.prev_cs == 0 and cs == 1:
                self.received.append(self.rx & 0xFF)
            self.prev_sck, self.prev_cs = sck, cs
        return 0xFF & ~(1 << self.miso) | (self.miso_level << self.miso)


# I2C minimum timings in 40 MHz cycles, rounded up, from the NXP UM10204
# characteristics table (standard mode 100 kHz, fast mode 400 kHz).
I2C_TIMING = {
    100_000: dict(t_low=188, t_high=160, t_su_sta=188, t_hd_sta=160, t_su_dat=10, t_su_sto=160, t_buf=188),
    400_000: dict(t_low=52, t_high=24, t_su_sta=24, t_hd_sta=24, t_su_dat=4, t_su_sto=24, t_buf=52),
}


def i2c_waveform(events, rate=400_000, hold=0, start=40):
    """Build an I2C bus waveform that meets the minimum timings exactly.

    events: sequence of "S" (START / repeated START), "P" (STOP), 0 or 1.
    hold: cycles from SCL falling to the next SDA change (the spec minimum is 0).
    Returns (pin_fn, expected_codes) where pin_fn(t) -> {SDA, SCL} on pins 1, 0.
    """
    T = I2C_TIMING[rate]
    changes, scl, sda, t = [], 1, 1, start
    expected = []

    def at(time, new_scl, new_sda):
        changes.append((time, new_scl, new_sda))

    for ev in events:
        if ev == "S":
            if scl == 0:                       # repeated START: release SDA, raise SCL
                t += hold; sda = 1; at(t, scl, sda)
                t += T["t_low"]; scl = 1; at(t, scl, sda)
                t += T["t_su_sta"]
            sda = 0; at(t, scl, sda)
            t += T["t_hd_sta"]; scl = 0; at(t, scl, sda)
            expected.append(2)
        elif ev == "P":
            t += hold; sda = 0; at(t, scl, sda)
            t += T["t_low"]; scl = 1; at(t, scl, sda)
            t += T["t_su_sto"]; sda = 1; at(t, scl, sda)
            t += T["t_buf"]
            expected.append(3)
        else:
            t += hold; sda = int(ev); at(t, scl, sda)
            t += max(T["t_low"], hold + T["t_su_dat"]) - hold; scl = 1; at(t, scl, sda)
            t += T["t_high"]; scl = 0; at(t, scl, sda)
            expected.append(int(ev))

    def fn(now):
        level_scl, level_sda = 1, 1
        for time, c, d in changes:
            if time > now:
                break
            level_scl, level_sda = c, d
        return (level_sda << 1) | level_scl

    return fn, expected, t
