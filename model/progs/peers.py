"""Independent protocol peers, written from the protocol definitions rather than
from the engine programs, used to judge the programs on the model."""


def level(rec, pin):
    """Resolved wire level with an external pull-up."""
    return (rec.uio_out >> pin & 1) if (rec.uio_oe >> pin & 1) else 1


def uart_decode(trace, pin, period):
    """Decode 8N1 frames from the output trace by sampling bit centres after
    each falling start edge. Returns (bytes, list of measured bit periods)."""
    lv = [(r.time, level(r, pin)) for r in trace]
    edges = [(t, l) for (t, l), (_, p) in zip(lv[1:], lv[:-1]) if l != p]
    data, periods, i = [], [], 0
    times = [t for t, _ in lv]
    start_t = times[0]
    at = {t: l for t, l in lv}
    while i < len(edges):
        t0, l0 = edges[i]
        if l0 != 0:
            i += 1
            continue
        if t0 + 9.5 * period > times[-1]:
            break
        byte = 0
        for b in range(8):
            c = int(t0 + (1.5 + b) * period)
            byte |= at[c] << b
        if at[int(t0 + 9.5 * period)] != 1:
            raise AssertionError(f"framing error at {t0}")
        data.append(byte)
        frame_edges = [t for t, _ in edges if t0 <= t < t0 + 10 * period]
        periods += [b - a for a, b in zip(frame_edges, frame_edges[1:])]
        while i < len(edges) and edges[i][0] < t0 + 9.5 * period:
            i += 1
    _ = start_t
    return data, periods


def uart_waveform(data, period, start=50, gap=0):
    """Return pin_fn(t) -> level for a transmitter with a (possibly fractional)
    bit period, used to test the receiver including baud mismatch."""
    frames = []
    t = start
    for byte in data:
        bits = [0] + [(byte >> b) & 1 for b in range(8)] + [1]
        frames.append((t, bits))
        t += 10 * period + gap

    def fn(now):
        for t0, bits in frames:
            if t0 <= now < t0 + 10 * period:
                return bits[int((now - t0) // period)]
        return 1
    return fn


class SpiTargetMode0:
    """Mode 0 target: on CS falling, present MSB of the response on MISO; shift
    the next bit out after each SCK falling edge; sample MOSI on SCK rising."""

    def __init__(self, system, responses, sck=0, mosi=1, miso=2, cs=3):
        self.s, self.responses = system, list(responses)
        self.sck, self.mosi, self.miso, self.cs = sck, mosi, miso, cs
        self.prev_sck, self.prev_cs = 0, 1
        self.out_byte, self.bit, self.rx, self.received = 0, 0, 0, []
        self.miso_level = 1
        self.sck_times = []

    def __call__(self, now):
        if self.s.trace:
            r = self.s.trace[-1]
            sck, cs, mosi = level(r, self.sck), level(r, self.cs), level(r, self.mosi)
            if self.prev_cs == 1 and cs == 0:
                self.out_byte = self.responses.pop(0) if self.responses else 0
                self.bit, self.rx = 7, 0
                self.miso_level = self.out_byte >> 7 & 1
            if cs == 0 and self.prev_sck == 0 and sck == 1:
                self.rx = (self.rx << 1) | mosi
                self.sck_times.append(r.time)
            if cs == 0 and self.prev_sck == 1 and sck == 0:
                self.bit -= 1
                if self.bit >= 0:
                    self.miso_level = self.out_byte >> self.bit & 1
            if self.prev_cs == 0 and cs == 1:
                self.received.append(self.rx & 0xFF)
            self.prev_sck, self.prev_cs = sck, cs
        return 0xFF & ~(1 << self.miso) | (self.miso_level << self.miso)
