"""Starter protocol programs judged by independent peers on the model."""
import pytest

from pemu_model import System
from progs.peers import SpiTarget, level, uart_decode, uart_waveform
from progs.protocols import FALSE_START, FRAMING_ERROR, RX_ERRORS, spi_controller, uart_rx, uart_tx

CLOCK = 40_000_000


def run_engine(prog, own, open_drain=0, time=0):
    s = System(time=time)
    s.configure_pins(own, 0, open_drain)
    s.engines[0].load(prog)
    s.host("start", 0)
    s.step()
    return s


def feed_tx(s, data, cycles, pin_fn=None):
    pending = list(data)
    for _ in range(cycles):
        e = s.engines[0]
        if pending and len(e.tx) < 16 and not s._host_ops:
            s.host("tx_write", 0, data=[pending.pop(0)])
        s.step(pin_fn(s.time) if pin_fn else 0xFF)


@pytest.mark.parametrize("baud", [9600, 115200])
def test_uart_tx_exact_bit_period(baud):
    period = round(CLOCK / baud)
    data = [0x55, 0x00, 0xFF, 0xA5]
    s = run_engine(uart_tx(period, pin=0), own=0x01)
    feed_tx(s, data, cycles=period * 12 * len(data) + 200)
    got, _ = uart_decode(s.trace, 0, period)
    assert got == data
    assert s.engines[0].fault is None
    # every transition inside a frame lands on start_edge + n * period exactly
    edges = [r.time for prev, r in zip(s.trace, s.trace[1:]) if level(prev, 0) != level(r, 0)]
    falls = [r.time for prev, r in zip(s.trace, s.trace[1:]) if level(prev, 0) == 1 and level(r, 0) == 0]
    for t in edges:
        start = max(f for f in falls if f <= t)
        assert (t - start) % period == 0


@pytest.mark.parametrize("mismatch", [-0.02, 0.0, 0.02])
def test_uart_rx_tolerates_peer_rate_mismatch(mismatch):
    period = round(CLOCK / 115200)
    data = [0x55, 0x00, 0xFF, 0xA5, 0x3C]
    peer = uart_waveform(data, period * (1 + mismatch), start=40, gap=period)
    s = run_engine(uart_rx(period, pin=1), own=0)
    s.run(int(period * 12 * len(data)) + 200, pin_fn=lambda t: peer(t) << 1)
    assert list(s.engines[0].rx) == data and s.engines[0].fault is None


def test_uart_rx_rejects_false_start():
    period = round(CLOCK / 115200)
    # A glitch shorter than half a bit, then a real byte.
    peer = uart_waveform([0x3C], period, start=40 + 3 * period, glitches=[(40, period // 4)])
    s = run_engine(uart_rx(period, pin=1), own=0)
    s.run(period * 16, pin_fn=lambda t: peer(t) << 1)
    assert list(s.engines[0].rx) == [0x3C] and s.engines[0].fault is None
    assert [tag for _, _, tag in s.markers] == [FALSE_START]


def test_uart_rx_framing_error_drops_byte_counts_and_recovers():
    period = round(CLOCK / 115200)
    # Second frame has a low stop bit; the line idles before the third frame.
    peer = uart_waveform([0x11, 0x22, 0x33], period, start=40, gap=2 * period, bad_stop={1})
    s = run_engine(uart_rx(period, pin=1), own=0)
    s.run(period * 40, pin_fn=lambda t: peer(t) << 1)
    e = s.engines[0]
    assert list(e.rx) == [0x11, 0x33] and e.fault is None
    assert [tag for _, _, tag in s.markers] == [FRAMING_ERROR]
    assert e.dmem[RX_ERRORS] == 1


@pytest.mark.parametrize("mode", [0, 1, 2, 3])
@pytest.mark.parametrize("half_wait", [None, 13])
def test_spi_all_modes_full_duplex(mode, half_wait):
    s = run_engine(spi_controller(mode, half_wait), own=0x0B)
    peer = SpiTarget(s, responses=[0xC3, 0x5A], mode=mode)
    pending = [0xA5, 0x0F]
    for _ in range(1200):
        if pending and not s._host_ops:
            s.host("tx_write", 0, data=[pending.pop(0)])
        s.step(peer(s.time))
    assert peer.received == [0xA5, 0x0F]
    assert list(s.engines[0].rx) == [0xC3, 0x5A]
    assert s.engines[0].fault is None
    # idle clock level matches CPOL between frames
    assert level(s.trace[-1], 0) == mode >> 1


def _i2c_events(seed):
    import random
    rng = random.Random(seed)
    ev = []
    for _ in range(4):
        ev.append("S")
        for _ in range(rng.randint(1, 3)):
            ev += [rng.randint(0, 1) for _ in range(9)]       # 8 data bits + ACK slot
            if rng.random() < 0.3:
                ev.append("S")                                # repeated START
        ev.append("P")
    return ev


@pytest.mark.parametrize("rate", [100_000, 400_000])
@pytest.mark.parametrize("hold", [0, 2])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_i2c_bus_monitor_classifies_every_event_at_minimum_timing(rate, hold, seed):
    from progs.peers import i2c_waveform
    from progs.protocols import i2c_bus_monitor
    pin_fn, expected, end = i2c_waveform(_i2c_events(seed), rate=rate, hold=hold)
    s = run_engine(i2c_bus_monitor(), own=0)
    got = []
    for _ in range(end + 200):
        e = s.engines[0]
        if e.rx and not s._host_ops:               # drain like a host so RX never fills
            s.host("rx_read", 0, count=1)
        s.step(pin_fn(s.time))
        for op, _, data in s.host_results:
            if op == "rx_read" and data:
                got += data
        s.host_results.clear()
    got += list(s.engines[0].rx)
    assert s.engines[0].fault is None
    assert got == expected
