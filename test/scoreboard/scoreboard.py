"""Cycle-by-cycle scoreboard: the RTL engine against the reference model.

A ``Recorder`` is a model ``System`` that also writes down, for every clock
edge, the inputs engine A saw (synchronized pins and host operations) and
engine A's full state after the edge. ``check`` replays exactly those inputs
into src/engine/pemu_engine.sv under Icarus Verilog and compares the two,
field by field, on every edge. Any existing model scenario becomes an RTL
test by building it on a Recorder instead of a System.

Closed-loop peers (an SPI target answering the engine's clock) run against
the model; their pin responses are replayed to the RTL. That is exact for as
long as the two agree, and the first disagreement is what gets reported.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "model"))
from pemu_model import System, isa  # noqa: E402
from pemu_model.engine import EXEC, FAULT, FETCH, STOPPED  # noqa: E402

STATE_CODE = {STOPPED: 0, FETCH: 1, EXEC: 2, FAULT: 3}
FIELDS = ["time", "state", "pc", "regs", "z", "lt", "isr", "osr", "anchor", "queue",
          "out_val", "out_oe", "fault_code", "fault_pc", "fault_word", "fault_time",
          "fault_mask", "more_errors", "tx_count", "rx_count", "rx_head", "events",
          "commit", "marker"]
FAULT_DETAIL = {"fault_pc", "fault_word", "fault_time", "fault_mask"}   # only meaningful with a fault

RTL = [os.path.join(ROOT, p) for p in (
    "src/engine/pemu_pkg.sv", "src/engine/pemu_decode.sv", "src/fu/alu.sv",
    "src/fu/wait_unit.sv", "src/fu/sched_unit.sv", "src/fu/fifo.sv",
    "src/engine/pemu_engine.sv", "test/scoreboard/tb_engine.sv")]


def rtl_available():
    return shutil.which("iverilog") is not None and all(os.path.exists(p) for p in RTL)


@dataclass
class Edge:
    pins: int
    start: int = 0
    stop: int = 0
    clear: int = 0
    tx: int | None = None      # byte pushed by the host on this edge
    rx_pop: int = 0


class Recorder(System):
    """Model system that records engine A's inputs and state on every edge."""

    def __init__(self, program, own=0, wait_limit=0, entry=0, open_drain=0):
        super().__init__()
        self.program = list(program)
        self.configure_pins(own, 0, open_drain)
        e = self.engines[0]
        e.wait_limit = wait_limit
        e.load(self.program, entry_pc=entry)
        self.config = (own, wait_limit, entry, len(self.program))
        self.edges, self.expected = [], []

    def step(self, pins=0xFF):
        ops = [op for op in self._host_ops if op[1] == 0]
        assert len(ops) <= 1, "the RTL harness takes one host operation per edge"
        n_results = len(self.host_results)
        record = super().step(pins)
        edge = Edge(pins=pins & 0xFF)
        for (op, _, data, count), (_, _, result) in zip(ops, self.host_results[n_results:]):
            if op == "start":
                edge.start = 1
            elif op == "stop":
                edge.stop = 1
            elif op == "clear_fault":
                edge.clear = 1
            elif op == "tx_write":
                assert len(data) == 1, "one byte per edge"
                if result:
                    edge.tx = data[0] & 0xFF
            elif op == "rx_read":
                assert count == 1, "one byte per edge"
                edge.rx_pop = 1 if result else 0
        self.edges.append(edge)
        self.expected.append(self._snapshot(record))
        return record

    def _apply_host_ops(self, tx_pre, rx_pre):
        # clear_fault is a host operation in the RTL; the base model exposes it on the engine.
        keep = []
        for op in self._host_ops:
            if op[0] == "clear_fault":
                self.engines[op[1]].clear_fault()
                self.host_results.append(("clear_fault", op[1], True))
            else:
                keep.append(op)
        self._host_ops = keep
        super()._apply_host_ops(tx_pre, rx_pre)

    def _snapshot(self, record):
        e = self.engines[0]
        f = e.fault
        marker = next((tag for t, n, tag in self.markers if t == record.time and n == 0), None)
        regs = e.regs[3] << 48 | e.regs[2] << 32 | e.regs[1] << 16 | e.regs[0]
        return {
            "time": record.time, "state": STATE_CODE[e.state], "pc": e.pc, "regs": regs,
            "z": int(e.z), "lt": int(e.lt), "isr": e.isr, "osr": e.osr, "anchor": e.anchor,
            "queue": len(e.queue), "out_val": e.out_val, "out_oe": e.out_oe,
            "fault_code": f.code if f else 0, "fault_pc": f.pc if f else 0,
            "fault_word": f.word if f else 0, "fault_time": f.time if f else 0,
            "fault_mask": f.mask if f else 0, "more_errors": int(e.more_errors),
            "tx_count": len(e.tx), "rx_count": len(e.rx), "rx_head": e.rx[0] if e.rx else 0,
            "events": self.events, "commit": int(record.committed[0] is not None),
            "marker": 0x100 | marker if marker is not None else 0,
        }


def run_rtl(rec, workdir):
    with open(os.path.join(workdir, "program.hex"), "w") as f:
        for w in rec.program:
            f.write(f"{w:08x}\n")
    own, wait_limit, entry, length = rec.config
    with open(os.path.join(workdir, "stim.txt"), "w") as f:
        f.write(f"{own:x} {wait_limit:x} {entry:x} {length:x}\n")
        for e in rec.edges:
            f.write(f"{e.pins:x} {e.start:x} {e.stop:x} {e.clear:x} "
                    f"{int(e.tx is not None):x} {(e.tx or 0):x} {e.rx_pop:x}\n")
    vvp = os.path.join(workdir, "tb.vvp")
    subprocess.run(["iverilog", "-g2012", "-o", vvp, "-s", "tb_engine", *RTL], check=True,
                   capture_output=True, text=True)
    subprocess.run(["vvp", "-n", vvp], cwd=workdir, check=True, capture_output=True, text=True)
    rows = []
    with open(os.path.join(workdir, "trace.txt")) as f:
        for line in f:
            rows.append(dict(zip(FIELDS, (int(v, 16) for v in line.split()))))
    return rows


def compare(rec, rows):
    """Return a list of (edge, field, model, rtl); empty when they agree everywhere."""
    out = []
    if len(rows) != len(rec.expected):
        out.append((min(len(rows), len(rec.expected)), "edges", len(rec.expected), len(rows)))
    for k, (want, got) in enumerate(zip(rec.expected, rows)):
        for name in FIELDS:
            if name in FAULT_DETAIL and want["fault_code"] == 0:
                continue
            if want[name] != got[name]:
                out.append((k, name, want[name], got[name]))
    return out


def check(rec, label=""):
    """Run the RTL on a recorded scenario; raise AssertionError at the first mismatch."""
    with tempfile.TemporaryDirectory() as d:
        rows = run_rtl(rec, d)
    diffs = compare(rec, rows)
    if diffs:
        k = diffs[0][0]
        lines = [f"{label}: {len(diffs)} field mismatches, first at edge {k}"]
        for edge, name, want, got in diffs[:8]:
            lines.append(f"  edge {edge} {name}: model {want:#x} rtl {got:#x}")
        lo = max(0, k - 3)
        for j in range(lo, min(k + 2, len(rows))):
            w, g = rec.expected[j], rows[j]
            word = rec.program[w["pc"]] if w["pc"] < len(rec.program) else 0
            lines.append(f"  edge {j} pins={rec.edges[j].pins:02x} model st={w['state']} pc={w['pc']} "
                         f"({isa.fields(word).op}) rtl st={g['state']} pc={g['pc']}")
        raise AssertionError("\n".join(lines))
    return len(rows)
