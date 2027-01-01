"""Assembler tests: encoding agrees with the independent model, every rule is
enforced, shipped firmware matches the model's reference programs, and the
static timing checker agrees with the model's run-time behaviour."""
import os

import pytest

from conftest import FIRMWARE
from pemu_asm import AsmError, analyse, assemble, listing
from pemu_asm.assembler import load_manifest
from pemu_model import System, isa
from progs import enc
from progs.protocols import i2c_bus_monitor, spi_controller, uart_rx, uart_tx


def one(src):
    return assemble(src + "\nhalt").words[0]


# ---- manifest vs independent model constants --------------------------------

def test_manifest_matches_model_constants():
    m = load_manifest()
    for name, code in m["opcodes"].items():
        assert isa.OPCODE_NAMES[code] == name
    ops = {k: v for k, v in m["alu"].items() if k != "imm_select"}
    assert ops == {k: getattr(isa, k.upper()) for k in ops} and sorted(ops.values()) == list(range(16))
    assert [m["branch"][k] for k in ("always", "z", "nz", "lt", "ge", "pin1", "pin0", "event")] == list(range(8))
    assert (m["timing"]["min_lead"], m["limits"]["program_words"]) == (isa.MIN_LEAD, isa.MAX_PROGRAM)


# ---- every instruction form: same word as the model's packer, and legal ------

FORMS = [
    ("halt", enc.halt()), ("barrier", enc.barrier()), ("ldi r2, 0xBEEF", enc.ldi(2, 0xBEEF)),
    ("ldi r1, -1", enc.ldi(1, 0xFFFF)), ("mov r1, r3", enc.mov(1, 3)), ("mov osr, r2", enc.mov_to_osr(2)),
    ("mov r0, isr", enc.mov_from_isr(0)), ("mov r3, osr", enc.mov_from_osr(3)),
    ("add r0, r1", enc.alu(isa.ADD, 0, 1)), ("sub r2, 5", enc.alui(isa.SUB, 2, 5)),
    ("and r1, 0xFF", enc.alui(isa.AND, 1, 0xFF)), ("or r1, r2", enc.alu(isa.OR, 1, 2)),
    ("xor r3, r0", enc.alu(isa.XOR, 3, 0)), ("shl r0, 4", enc.alui(isa.SHL, 0, 4)),
    ("shr r0, r1", enc.alu(isa.SHR, 0, 1)), ("cmp r0, 3", enc.alui(isa.CMP, 0, 3)),
    ("andn r1, 0x0F", enc.alui(isa.ANDN, 1, 0x0F)), ("asr r2, 1", enc.alui(isa.ASR, 2, 1)),
    ("rol r0, r1", enc.alu(isa.ROL, 0, 1)), ("ror r3, 4", enc.alui(isa.ROR, 3, 4)),
    ("brev r1", enc.alu(isa.BREV, 1, 0)), ("bswap r2", enc.alu(isa.BSWAP, 2, 0)),
    ("popc r0", enc.alu(isa.POPC, 0, 0)), ("clz r3", enc.alu(isa.CLZ, 3, 0)),
    ("ld8 r1, r0, 63", enc.ld8(1, 0, 63)), ("st8 r2, r3, 4", enc.st8(2, 3, 4)),
    ("gpio.out 0x0F, 0x05", enc.gpio_val(0x0F, 0x05)), ("gpio.oe 0x0F, 0x0F", enc.gpio_oe(0x0F, 0x0F)),
    ("sample r1, 0x03", enc.sample(1, 0x03)), ("sample.take r2", enc.sample_take(2)),
    ("shift tx=3", enc.shift(tx=True, tx_pin=3)), ("shift rx=5, msb", enc.shift(rx=True, rx_pin=5, msb=True)),
    ("shift tx=1, rx=2, msb", enc.shift(tx=True, rx=True, msb=True, tx_pin=1, rx_pin=2)),
    ("shift.clear", enc.shift_clear()), ("pull r1", enc.pull(1)), ("pull osr", enc.pull_osr()),
    ("pull osr_hi", enc.pull_osr(high=True)), ("push r3", enc.push(3)), ("push isr", enc.push_isr()),
    ("wait 1000", enc.wait(1000)), ("waitpin.rise 2", enc.waitpin(isa.W_RISE, 2)),
    ("waitpin.fall 7, latch", enc.waitpin(isa.W_FALL, 7, latch=True)), ("waitpin.low 0", enc.waitpin(isa.W_LOW, 0)),
    ("time r2", enc.time_(2)), ("anchor.now", enc.anchor_now()), ("anchor.add 347", enc.anchor_add(347)),
    ("anchor.pair r0", enc.anchor_pair(0)), ("sched.drive r1, 16", enc.sched(isa.S_DRIVE, 1, 16)),
    ("sched.release r0, 100", enc.sched(isa.S_RELEASE, 0, 100)), ("sched.sample r2, 0", enc.sched(isa.S_SAMPLE, 2, 0)),
    ("event.post 1", enc.event(isa.E_POST, 1)), ("event.observe r2, 0", enc.event(isa.E_OBSERVE, 0, rd=2)),
    ("event.take 0", enc.event(isa.E_TAKE, 0)), ("mark 0x5A", enc.mark(0x5A)),
]


@pytest.mark.parametrize("src,expected", FORMS, ids=[f[0] for f in FORMS])
def test_every_form_encodes_like_the_model_and_is_legal(src, expected):
    word = one(src)
    assert word == expected
    isa.decode(word)                        # raises IllegalInstruction if the engine would reject it


def test_branch_forms_resolve_labels():
    img = assemble("top: b.pin0 3, top\n b.event 1, top\n loop r2, top\n b.nz top\n b top\n halt")
    assert img.words[:5] == [enc.branch(isa.B_PIN0, 0, arg=3), enc.branch(isa.B_EVENT, 0, arg=1),
                             enc.loop(2, 0), enc.branch(isa.B_NZ, 0), enc.branch(isa.B_ALWAYS, 0)]


def test_equ_config_entry_and_crc():
    img = assemble(".equ P, 40000000 // 115200\n.config own=0x0F, open_drain=1<<1, wait_limit=500\n"
                   ".entry go\n halt\ngo: wait P\n halt")
    assert img.words[1] == enc.wait(347)
    assert img.entry == 1 and img.config == {"own": 0x0F, "open_drain": 2, "wait_limit": 500}
    assert img.crc32 == isa.image_crc32(img.words)


# ---- every rule is enforced with a clear message -----------------------------

@pytest.mark.parametrize("src,msg", [
    ("frob r0", "unknown instruction"), ("ldi r4, 1", "register"), ("ldi r0", "takes 2 operand"),
    ("gpio.out 0x100, 0", "out of range"), ("shift", "needs tx=PIN"), ("shift tx=8", "pin 8"),
    ("waitpin.rise 1, now", "PIN, latch"), ("waitpin 1", "waitpin.low"), ("time r1", "even register"),
    ("anchor.pair r3", "even register"), ("b nowhere", "unknown name"), ("b.often x", "branch condition"),
    ("x: halt\nx: halt", "duplicate name"), ("b 9", "outside"), ("event.post 2", "event flag"),
    ("ldi r0, 0x10000", "out of range"), (".config speed=3", "unknown .config"), (".entry nowhere", "unknown label"),
    ("sched.later r0, 4", "sched.drive"), ("mark 256", "marker tag"),
    ("popc r0, r1", "takes 1 operand"), ("brev 3", "register"), ("andn r0", "takes 2 operand"),
    ("shift tx=1, tx=2", "tx= twice"), ("shift rx=1, tx=0, rx=3", "rx= twice"),
    ("shl r0, 16", "shift amount 16 out of range 0..15"), ("ror r1, 0x20", "shift amount"),
])
def test_errors(src, msg):
    with pytest.raises(AsmError, match=msg):
        assemble(src + "\nhalt")


def test_program_size_limit():
    assert len(assemble("halt\n" * 64, max_words=64).words) == 64
    with pytest.raises(AsmError, match="exceeds 64 words"):
        assemble("halt\n" * 65, max_words=64)


# ---- shipped firmware == the model's reference programs ---------------------

@pytest.mark.parametrize("name,reference", [
    ("uart_tx", uart_tx(347, pin=0)), ("uart_rx", uart_rx(347, pin=1)),
    ("spi_mode0", spi_controller(0)), ("i2c_monitor", i2c_bus_monitor()),
])
def test_firmware_matches_model_reference(name, reference):
    src = open(os.path.join(FIRMWARE, f"{name}.pasm")).read()
    img = assemble(src)
    assert img.words == reference
    for w in img.words:
        isa.decode(w)


def test_firmware_runs_end_to_end_on_model():
    from progs.peers import uart_decode
    img = assemble(open(os.path.join(FIRMWARE, "uart_tx.pasm")).read())
    s = System()
    s.configure_pins(img.config["own"], 0, 0)
    s.engines[0].load(img.words, img.entry)
    s.host("start", 0)
    s.step()
    data = [0x4A, 0x53]
    for _ in range(347 * 25):
        if data and not s._host_ops:
            s.host("tx_write", 0, data=[data.pop(0)])
        s.step()
    assert uart_decode(s.trace, 0, 347)[0] == [0x4A, 0x53]


# ---- static timing checker agrees with the model ----------------------------

def _uart_src(lead=16, period=347):
    src = open(os.path.join(FIRMWARE, "uart_tx.pasm")).read()
    return (src.replace(".equ LEAD, 16", f".equ LEAD, {lead}")
               .replace(".equ PERIOD, (CLOCK_HZ + BAUD // 2) // BAUD", f".equ PERIOD, {period}"))


@pytest.mark.parametrize("lead,level", [(8, "fail"), (13, "fail"), (14, "ok"), (16, "ok")])
def test_checker_catches_the_lead_bug_found_on_the_model(lead, level):
    findings = analyse(assemble(_uart_src(lead=lead)))
    first = [f for f in findings if f.message.startswith("sched")]
    assert first[0].level == level


def _model_faults(words, period):
    s = System()
    s.configure_pins(1, 0, 0)
    s.engines[0].load(words)
    s.host("start", 0)
    s.step()
    data = [0x55, 0xA5, 0x0F]
    for _ in range(period * 40 + 400):
        if data and not s._host_ops:
            s.host("tx_write", 0, data=[data.pop(0)])
        s.step()
    return s.engines[0].fault is not None


@pytest.mark.parametrize("period", [12, 14, 15, 16, 17, 40])
def test_static_loop_rate_agrees_with_model_run(period):
    # A bit period shorter than one pass of the loop makes later bits late.
    img = assemble(_uart_src(period=period))
    sched = [f for f in analyse(img) if f.message.startswith("sched")][0]
    assert sched.level in ("ok", "fail")
    assert (sched.level == "fail") == _model_faults(img.words, period)


def test_listing_shows_cycles_and_crc():
    img = assemble(open(os.path.join(FIRMWARE, "uart_tx.pasm")).read())
    text = listing(img)
    assert f"CRC32 0x{img.crc32:08X}" in text and "   349  wait" in text and "2+  next:" in text


def test_cli_writes_outputs(tmp_path):
    from pemu_asm.__main__ import main
    out = tmp_path / "uart"
    assert main([os.path.join(FIRMWARE, "uart_tx.pasm"), "-o", str(out)]) == 0
    assert (tmp_path / "uart.hex").read_text().count("\n") == 18
    assert '"crc32"' in (tmp_path / "uart.json").read_text()
    bad = tmp_path / "bad.pasm"
    bad.write_text(_uart_src(lead=8))
    assert main([str(bad), "-o", str(tmp_path / "bad")]) == 1
