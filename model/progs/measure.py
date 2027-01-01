"""Measure starter-protocol budgets on the reference model.

Usage:  python -m progs.measure   (from the model/ directory)
Prints the markdown tables used in docs/protocols/requirements-sheet.md.
"""
import sys

from pemu_model import System
from progs.peers import SpiTarget, level, uart_decode, uart_waveform
from progs.protocols import i2c_bus_monitor, spi_controller, uart_rx, uart_tx
from progs.peers import i2c_waveform

CLOCK = 40_000_000
DATA = [0x55, 0x00, 0xFF, 0xA5, 0x3C]


def _engine(prog, own):
    s = System()
    s.configure_pins(own, 0, 0)
    s.engines[0].load(prog)
    s.host("start", 0)
    s.step()
    return s


def uart_tx_ok(period):
    s = _engine(uart_tx(period), 0x01)
    pending = list(DATA)
    for _ in range(period * 12 * len(DATA) + 400):
        if pending and not s._host_ops:
            s.host("tx_write", 0, data=[pending.pop(0)])
        s.step()
    if s.engines[0].fault:
        return False
    try:
        got, _ = uart_decode(s.trace, 0, period)
    except (AssertionError, KeyError):
        return False
    return got == DATA


def uart_rx_ok(period, mismatch=0.02):
    for m in (-mismatch, 0.0, mismatch):
        s = _engine(uart_rx(period), 0)
        peer = uart_waveform(DATA, period * (1 + m), start=40, gap=period)
        s.run(int(period * 12 * len(DATA)) + 400, pin_fn=lambda t: peer(t) << 1)
        if s.engines[0].fault or list(s.engines[0].rx) != DATA:
            return False
    return True


def first_passing(check, lo, hi):
    for p in range(lo, hi):
        if check(p):
            return p
    return None


def spi_measure(half_wait, mode=0):
    s = _engine(spi_controller(mode, half_wait), 0x0B)
    peer = SpiTarget(s, responses=[0xC3, 0x5A], mode=mode)
    pending = [0xA5, 0x0F]
    for _ in range(2 * 8 * (14 + 2 * (half_wait or 0)) + 600):
        if pending and not s._host_ops:
            s.host("tx_write", 0, data=[pending.pop(0)])
        s.step(peer(s.time))
    ok = peer.received == [0xA5, 0x0F] and list(s.engines[0].rx) == [0xC3, 0x5A]
    rises = peer.sample_times
    period = rises[1] - rises[0]
    highs = [r.time for p, r in zip(s.trace, s.trace[1:]) if level(p, 0) == 0 and level(r, 0) == 1]
    lows = [r.time for p, r in zip(s.trace, s.trace[1:]) if level(p, 0) == 1 and level(r, 0) == 0]
    high_time = min(t for t in lows if t > highs[0]) - highs[0]
    gaps = [b - a for a, b in zip(rises[7::8], rises[8::8])]
    return ok, period, high_time, gaps[0] if gaps else None


def i2c_ok(rate, poll_pad=0, hold=0, seeds=(1, 2, 3)):
    import random
    for seed in seeds:
        rng = random.Random(seed)
        ev = []
        for _ in range(4):
            ev.append("S")
            for _ in range(rng.randint(1, 3)):
                ev += [rng.randint(0, 1) for _ in range(9)]
                if rng.random() < 0.3:
                    ev.append("S")
            ev.append("P")
        pin_fn, expected, end = i2c_waveform(ev, rate=rate, hold=hold)
        s = _engine(i2c_bus_monitor(poll_pad=poll_pad), 0)
        got = []
        for _ in range(end + 200):
            if s.engines[0].rx and not s._host_ops:
                s.host("rx_read", 0, count=1)
            s.step(pin_fn(s.time))
            got += [b for op, _, d in s.host_results if op == "rx_read" and d for b in d]
            s.host_results.clear()
        got += list(s.engines[0].rx)
        if s.engines[0].fault or got != expected:
            return False
    return True


def main(out=sys.stdout):
    tx_min = first_passing(uart_tx_ok, 4, 80)
    rx_min = first_passing(uart_rx_ok, 4, 80)
    out.write("| Program | Words | Minimum bit period (cycles) | Max rate at 40 MHz | 115200 baud period |\n")
    out.write("|---|---|---|---|---|\n")
    out.write(f"| UART TX | {len(uart_tx(347))} | {tx_min} | {CLOCK / tx_min / 1e6:.2f} Mbaud | 347 (ok: {uart_tx_ok(347)}) |\n")
    out.write(f"| UART RX (+/-2% peer) | {len(uart_rx(347))} | {rx_min} | {CLOCK / rx_min / 1e6:.2f} Mbaud | 347 (ok: {uart_rx_ok(347)}) |\n")
    out.write("\n| I2C bus monitor | Words | Poll period (cycles) | Passes | First failing poll period |\n")
    out.write("|---|---|---|---|---|\n")
    for rate in (100_000, 400_000):
        ok = i2c_ok(rate) and i2c_ok(rate, hold=2)
        first_fail = next(p for p in range(2, 400, 2) if not i2c_ok(rate, poll_pad=p)) if rate == 400_000 else None
        fail_txt = f"{6 + first_fail} cycles" if first_fail else "not measured"
        out.write(f"| {rate // 1000} kHz | {len(i2c_bus_monitor())} | 6 | {ok} | {fail_txt} |\n")
    out.write("\n| SPI controller, modes 0-3 | Words | SCK period (cycles) | SCK at 40 MHz | High time | Sample-to-sample across bytes | All 4 modes pass |\n")
    out.write("|---|---|---|---|---|---|---|\n")
    for hw in (None, 0, 13, 193):
        ok, period, high, gap = spi_measure(hw)
        ok = ok and all(spi_measure(hw, mode)[0] for mode in (1, 2, 3))
        label = "no WAIT" if hw is None else f"WAIT {hw}"
        out.write(f"| {label} | {len(spi_controller(0, hw))} | {period} | {CLOCK / period / 1e6:.3f} MHz | "
                  f"{high} | {gap} | {ok} |\n")


if __name__ == "__main__":
    main()
