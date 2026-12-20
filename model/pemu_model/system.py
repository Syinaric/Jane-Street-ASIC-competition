"""Two-engine system model: shared timebase, event flags, pin control and the
host-visible queue rules (docs/architecture/{timing,pins-and-reset,memory}.md).

The model's input is the *synchronized* protocol pin view. The two-flop
synchronizer latency in pin_ctrl is a constant pipeline offset that the
RTL comparison harness applies at the boundary, so it is not modelled here.
"""
from dataclasses import dataclass

from . import isa
from .engine import Engine, EdgeView, STOPPED, FAULT


@dataclass
class EdgeRecord:
    time: int          # T(k)
    uio_oe: int        # registered outputs after edge k
    uio_out: int
    committed: tuple   # (engine A mnemonic or None, engine B mnemonic or None)


class System:
    def __init__(self, time=0):
        self.engines = [Engine(0), Engine(1)]
        self.time = time & 0xFFFFFFFF      # T(k) for the next edge
        self.events = 0
        self.owner = [None] * 8            # None, 0 (A) or 1 (B) per uio pin
        self.open_drain = 0
        self.markers = []                  # (time, engine, tag)
        self.trace = []
        self._host_ops = []
        self.host_results = []

    # ----- configuration (both engines stopped, queues empty) ------------
    def configure_pins(self, own_a=0, own_b=0, open_drain=0):
        assert own_a & own_b == 0, "ownership masks must be disjoint"
        for e in self.engines:
            assert not e.running and not e.queue, "ownership changes need stopped engines"
        self.owner = [0 if own_a >> i & 1 else 1 if own_b >> i & 1 else None for i in range(8)]
        self.engines[0].own_mask = own_a
        self.engines[1].own_mask = own_b
        self.open_drain = open_drain & 0xFF

    # ----- host operations applied on the next edge -----------------------
    def host(self, op, engine=0, data=None, count=0):
        """Queue a host operation: start, stop, tx_write, rx_read."""
        self._host_ops.append((op, engine, data, count))

    # ----- pin control ------------------------------------------------------
    def outputs(self):
        oe = out = 0
        for i in range(8):
            o = self.owner[i]
            if o is None:
                continue
            e = self.engines[o]
            req_oe = e.out_oe >> i & 1
            req_val = e.out_val >> i & 1
            if self.open_drain >> i & 1:
                drive = req_oe and not req_val     # requested one -> release
                oe |= drive << i                   # out stays 0: never drives high
            else:
                oe |= req_oe << i
                out |= (req_val & req_oe) << i
        return oe, out

    # ----- one clock edge ---------------------------------------------------
    def step(self, pins=0xFF):
        t = self.time
        view = EdgeView(time=t, pins=pins & 0xFF, events=self.events)
        tx_pre = [len(e.tx) for e in self.engines]
        rx_pre = [len(e.rx) for e in self.engines]

        effects = [e.evaluate(view) for e in self.engines]

        # event flags: takes clear, then posts set (simultaneous post wins)
        take = post = 0
        for fx in effects:
            take |= fx.event_take
            post |= fx.event_post
        self.events = (self.events & ~take | post) & 0x3
        for n, fx in enumerate(effects):
            if fx.marker is not None:
                self.markers.append((t, n, fx.marker))

        self._apply_host_ops(tx_pre, rx_pre)
        oe, out = self.outputs()
        self.trace.append(EdgeRecord(t, oe, out, tuple(fx.committed for fx in effects)))
        self.time = (t + 1) & 0xFFFFFFFF
        return self.trace[-1]

    def _apply_host_ops(self, tx_pre, rx_pre):
        ops, self._host_ops = self._host_ops, []
        for op, n, data, count in ops:
            e = self.engines[n]
            if op == "start":
                self.host_results.append(("start", n, e.start()))
            elif op == "stop":
                e.stop()
                self.host_results.append(("stop", n, True))
            elif op == "tx_write":
                # capacity from pre-edge occupancy: a concurrent PULL does not make room
                ok = 1 <= len(data) <= 4 and tx_pre[n] + len(data) <= isa.FIFO_DEPTH
                if ok:
                    e.tx.extend(b & 0xFF for b in data)
                    tx_pre[n] += len(data)
                self.host_results.append(("tx_write", n, ok))
            elif op == "rx_read":
                # availability from pre-edge occupancy: a concurrent PUSH does not count
                ok = 1 <= count <= 4 and rx_pre[n] >= count
                got = [e.rx.popleft() for _ in range(count)] if ok else None
                if ok:
                    rx_pre[n] -= count
                self.host_results.append(("rx_read", n, got))
            else:
                raise ValueError(op)

    # ----- convenience --------------------------------------------------------
    def run(self, cycles, pins=0xFF, pin_fn=None):
        for _ in range(cycles):
            p = pin_fn(self.time) if pin_fn else pins
            self.step(p)

    def run_until(self, cond, limit=1_000_000, pins=0xFF, pin_fn=None):
        for _ in range(limit):
            if cond():
                return True
            p = pin_fn(self.time) if pin_fn else pins
            self.step(p)
        return cond()


def pin_edges(trace, pin):
    """(time, level) whenever the resolved level of `pin` changes. Released
    (not driven) is reported as 1, as with an external pull-up."""
    out, last = [], None
    for r in trace:
        driven = r.uio_oe >> pin & 1
        level = (r.uio_out >> pin & 1) if driven else 1
        if level != last:
            out.append((r.time, level))
            last = level
    return out


__all__ = ["System", "pin_edges", "STOPPED", "FAULT"]
