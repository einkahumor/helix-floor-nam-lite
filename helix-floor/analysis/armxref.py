#!/usr/bin/env python3
"""Find 32-bit literals in the main program (Entry 0, ARM): who points at an address or constant.
Usage: armxref.py [--hxf file] <hex value> [more...]   (default file: the stock 3.80.0 .hxf)"""
import struct
import sys
from _common import STOCK, main_image

args = sys.argv[1:]
path = STOCK
if "--hxf" in args:
    i = args.index("--hxf"); path = args[i + 1]; del args[i:i + 2]
im = main_image(path)
targets = {int(x, 16) for x in args}
for _, p, l, a, _ in im.segs:
    b = im.rd(a, l)
    for o in range(0, l - 3, 2):
        v = struct.unpack_from('<I', b, o)[0]
        if v in targets:
            print(f"lit {a + o:08x} -> {v:08x}")
