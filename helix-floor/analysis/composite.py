#!/usr/bin/env python3
"""Blob 0 composites: header, then each member's type, enable list, flags, in/out buffers, init list, memory.
Usage: composite.py <hxf/l6ia> <composite id hex> [more ids...]   e.g. composite.py GK11.hxf 6000e0"""
import sys
from _common import load
from stage_gate_key2 import table, init_list, header

_, _, _, b0 = load(sys.argv[1])
io = lambda r, k: [b0[r[k + 1] + j] for j in range(r[k])]
for c in sys.argv[2:]:
    c = int(c, 16)
    print("==", hex(c), "header", header(b0, c)[1])
    for r in table(b0, c):
        print(" ", r[0], hex(r[6]), "en", r[1], "f4", r[4], "in", io(r, 7), "out", io(r, 9),
              "init", init_list(b0, r), "mem", r[13:16])
