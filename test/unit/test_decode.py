"""RTL decoder vs the independent reference model.

Covers every opcode x rd x ra x options value (32 * 4 * 4 * 128 = 65536
combinations) with field-boundary immediates, plus random words. Expected
legality comes from model/pemu_model/isa.py, which was written separately
from the RTL. Run: python3 -m pytest -q test/unit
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

IMMS = [0x0000, 0x0001, 0x0007, 0x0008, 0x003F, 0x0040, 0x00FF, 0x0100,
        0x01FF, 0x0200, 0x07FF, 0x0800, 0x8000, 0xFFFF]


def legal(word):
    try:
        isa.decode(word)
        return 1
    except isa.IllegalInstruction:
        return 0


def vectors(n_random=50000, seed=1):
    out = []
    for op in range(32):
        for rd in range(4):
            for ra in range(4):
                for opt in range(128):
                    for imm in IMMS:
                        out.append((op << 27) | (rd << 25) | (ra << 23) | (opt << 16) | imm)
    rng = random.Random(seed)
    out += [rng.getrandbits(32) for _ in range(n_random)]
    return out


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="iverilog not installed")
def test_decoder_matches_model(tmp_path):
    words = vectors()
    with open(tmp_path / "vectors.txt", "w") as f:
        for w in words:
            f.write(f"{w:08x} {legal(w)}\n")
    src = os.path.join(ROOT, "src", "engine")
    subprocess.run(["iverilog", "-g2012", "-o", str(tmp_path / "tb.vvp"), "-s", "tb_decode",
                    os.path.join(src, "pemu_pkg.sv"), os.path.join(src, "pemu_decode.sv"),
                    os.path.join(os.path.dirname(__file__), "tb_decode.sv")], check=True)
    run = subprocess.run(["vvp", "-n", str(tmp_path / "tb.vvp")], cwd=tmp_path,
                         capture_output=True, text=True, check=True)
    print(run.stdout)
    assert f"CHECKED {len(words)} vectors, 0 mismatches" in run.stdout, run.stdout


def test_vectors_include_both_outcomes_for_every_defined_opcode():
    seen = {}
    for w in vectors(n_random=0):
        seen.setdefault(w >> 27, set()).add(legal(w))
    for op in range(21):
        assert seen[op] == {0, 1}, f"opcode {op} lacks a legal or an illegal vector"
    for op in range(21, 32):
        assert seen[op] == {0}
