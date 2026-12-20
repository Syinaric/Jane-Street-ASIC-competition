"""Starter protocol programs judged by independent peers on the model."""
import pytest

from pemu_model import System
from progs.peers import SpiTargetMode0, level, uart_decode, uart_waveform
from progs.protocols import spi_controller_mode0, uart_rx, uart_tx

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


@pytest.mark.parametrize("half_wait", [None, 13])
def test_spi_mode0_full_duplex(half_wait):
    s = run_engine(spi_controller_mode0(half_wait), own=0x0B)
    peer = SpiTargetMode0(s, responses=[0xC3, 0x5A])
    pending = [0xA5, 0x0F]
    for _ in range(1200):
        if pending and not s._host_ops:
            s.host("tx_write", 0, data=[pending.pop(0)])
        s.step(peer(s.time))
    assert peer.received == [0xA5, 0x0F]
    assert list(s.engines[0].rx) == [0xC3, 0x5A]
    assert s.engines[0].fault is None
