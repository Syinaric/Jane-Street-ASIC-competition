"""Command line: python -m pemu_asm program.pasm [-o out] [--max-words N] [--clock-hz F]

Writes <out>.hex (one 32-bit word per line), <out>.lst (listing with cycle
costs and timing report) and <out>.json (image, CRC32, entry, config, source
map) for the host loader. Exits 1 on an assembly error or a timing FAIL.
"""
import argparse
import json
import sys
from pathlib import Path

from .assembler import AsmError, assemble
from .timing import analyse, listing, report


def main(argv=None):
    p = argparse.ArgumentParser(prog="pemu_asm", description=__doc__.splitlines()[0])
    p.add_argument("source")
    p.add_argument("-o", "--out", help="output path without extension (default: next to the source)")
    p.add_argument("--max-words", type=int, default=None, help="program memory size (default 256)")
    p.add_argument("--clock-hz", type=float, default=40e6)
    args = p.parse_args(argv)

    src = Path(args.source)
    try:
        image = assemble(src.read_text(), max_words=args.max_words)
    except AsmError as e:
        print(f"{src}:{e}", file=sys.stderr)
        return 1
    findings = analyse(image)
    out = Path(args.out) if args.out else src.with_suffix("")
    out.with_suffix(".hex").write_text("".join(f"{w:08X}\n" for w in image.words))
    out.with_suffix(".lst").write_text(listing(image, args.clock_hz) + "\n\n" + report(findings) + "\n")
    out.with_suffix(".json").write_text(json.dumps({
        "format": "pemu-image",
        "contract": "0.1",
        "words": [f"0x{w:08X}" for w in image.words],
        "length": len(image.words),
        "crc32": f"0x{image.crc32:08X}",
        "entry": image.entry,
        "config": image.config,
        "source_lines": [s.line_no for s in image.statements],
        "timing": [{"level": f.level, "address": f.address, "message": f.message} for f in findings],
    }, indent=2) + "\n")
    print(report(findings))
    print(f"{src}: {len(image.words)} words, CRC32 0x{image.crc32:08X} -> {out}.hex/.lst/.json")
    return 1 if any(f.level == "fail" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
