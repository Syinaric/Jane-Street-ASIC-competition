# Reference model

Independent cycle-level Python model of the two-engine protocol emulator, written from the version 0.1 contracts in `docs/architecture`. See [docs/verification/reference-model.md](../docs/verification/reference-model.md) for scope and the open interpretation questions, and [docs/protocols/requirements-sheet.md](../docs/protocols/requirements-sheet.md) for protocol budget results.

```
pemu_model/   isa.py (decode + legality), engine.py (one engine), system.py (two engines, pins, queues, events)
progs/        enc.py (test field packer), protocols.py (UART, SPI modes 0-3, I2C monitor), peers.py (independent peers), measure.py
tests/        test_engine.py (contract unit tests), test_protocols.py (programs judged by peers)
```

Requires Python 3.10+ and pytest (already in `test/requirements.txt`).

```
python3 -m pytest -q tests
python3 -m progs.measure
```
