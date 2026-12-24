"""src/fu/alu.sv vs the reference model's ALU.

Every operation on boundary operands (0, 1, 0x7FFF, 0x8000, 0xFFFF, byte
masks, every shift amount) plus 3000 random pairs each. CMP is checked the
way the engine uses it: Z for equality, LT = !carry. Run: python3 -m pytest -q test/unit
"""
import os
import random
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "model"))
from pemu_model import isa  # noqa: E402
from pemu_model.engine import _alu  # noqa: E402

ALU_SV = os.path.join(ROOT, "src", "fu", "alu.sv")
EDGES = [0x0000, 0x0001, 0x7FFF, 0x8000, 0xFFFF, 0x00FF, 0xFF00, 0x1234]


def vectors(seed=1):
    rng = random.Random(seed)
    for op in range(16):
        pairs = [(a, b) for a in EDGES for b in EDGES + list(range(17))]
        pairs += [(rng.getrandbits(16), rng.getrandbits(16)) for _ in range(3000)]
        for a, b in pairs:
            if op == isa.CMP:
                yield op, a, b, a, int(a == b), int(a < b)
            else:
                y = _alu(op, a, b)
                yield op, a, b, y, int(y == 0), 2


@pytest.mark.skipif(shutil.which("iverilog") is None or not os.path.exists(ALU_SV),
                    reason="needs iverilog and src/fu/alu.sv")
def test_alu_matches_model(tmp_path):
    rows = list(vectors())
    with open(tmp_path / "vectors.txt", "w") as f:
        for op, a, b, y, z, lt in rows:
            f.write(f"{op:x} {a:04x} {b:04x} {y:04x} {z} {lt}\n")
    subprocess.run(["iverilog", "-g2012", "-o", str(tmp_path / "tb.vvp"), "-s", "tb_alu", ALU_SV,
                    os.path.join(os.path.dirname(__file__), "tb_alu.sv")], check=True)
    run = subprocess.run(["vvp", "-n", str(tmp_path / "tb.vvp")], cwd=tmp_path,
                         capture_output=True, text=True, check=True)
    print(run.stdout)
    assert f"CHECKED {len(rows)} vectors, 0 mismatches" in run.stdout, run.stdout
