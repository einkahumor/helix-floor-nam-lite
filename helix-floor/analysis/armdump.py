#!/usr/bin/env python3
"""Write listings of the main program (Entry 0, ARM Thumb): full disassembly and/or printable strings.
Usage: armdump.py [--hxf file] --asm out.txt | --strings out.txt   (default file: the stock 3.80.0 .hxf)
The full listing is ~16 MB; write it to a scratch folder, not the repo."""
import re
import sys
from _common import STOCK, main_image

args = sys.argv[1:]
path = STOCK
if "--hxf" in args:
    i = args.index("--hxf"); path = args[i + 1]; del args[i:i + 2]
im = main_image(path)
if "--strings" in args:
    with open(args[args.index("--strings") + 1], "w") as out:
        for _, p, l, a, _ in im.segs:
            for m in re.finditer(rb'[\x20-\x7e]{5,}', im.rd(a, l)):
                out.write(f"{a + m.start():08x} {m.group().decode()}\n")
if "--asm" in args:
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB); md.skipdata = True
    with open(args[args.index("--asm") + 1], "w") as out:
        for _, p, l, a, _ in im.segs:
            if l < 0x1000:
                continue
            for ins in md.disasm(im.rd(a, l), a):
                out.write(f"{ins.address:08x}: {ins.mnemonic} {ins.op_str}\n")
