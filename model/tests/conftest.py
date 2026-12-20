import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)

import pytest  # noqa: E402

from pemu_model import System  # noqa: E402


@pytest.fixture
def make():
    """make(program, own_a=0xFF, ...) -> started System on the edge after START."""
    def _make(prog, own_a=0xFF, own_b=0, open_drain=0, time=0, wait_limit=0, start=True):
        s = System(time=time)
        s.configure_pins(own_a, own_b, open_drain)
        e = s.engines[0]
        e.wait_limit = wait_limit
        e.load(prog)
        if start:
            s.host("start", 0)
            s.step()          # START accepted on this edge (k)
        return s
    return _make


def commits(s, engine=0):
    """List of (T(k), mnemonic) for committed instructions."""
    return [(r.time, r.committed[engine]) for r in s.trace if r.committed[engine]]
