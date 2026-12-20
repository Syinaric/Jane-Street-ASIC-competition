"""Independent reference model of the two-engine protocol emulator.

Written from the version 0.1 contracts in docs/architecture without importing
any RTL or assembler code, so that model/RTL agreement is meaningful.
"""
from .engine import Engine, STOPPED, FETCH, EXEC, FAULT
from .system import System, pin_edges

__all__ = ["Engine", "System", "pin_edges", "STOPPED", "FETCH", "EXEC", "FAULT"]
