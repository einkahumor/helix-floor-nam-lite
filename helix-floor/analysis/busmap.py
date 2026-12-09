#!/usr/bin/env python3
"""Every bus and link member in Blob 0: who reads / writes which mono or stereo bus, who sends / receives
which link channel. Usage: busmap.py <hxf/l6ia> [--all]  (default: summary per bus / channel)"""
import collections
import sys
from _common import load
from stage_gate_key2 import table, init_list

KIND = {0x2618: "mono read", 0x12e: "mono peek", 0x25e6: "mono write", 0x100: "mono overwrite",
        0x261a: "stereo read", 0x25e8: "stereo write", 0x232a: "link send", 0x232b: "link recv",
        0x20f: "stereo listenwrite", 0x105: "stereo listenread"}   # Key Listen builds (13+); unused ids in stock
_, _, _, b0 = load(sys.argv[1])
use = collections.defaultdict(list)
for c in range(0x600000, 0x600000 + b0[0xf]):
    try:
        t = table(b0, c)
    except Exception:
        continue
    for r in t:
        k = KIND.get(r[6])
        if not k:
            continue
        il = init_list(b0, r)
        n = il[1] if len(il) > 1 else il
        where = {0x600000: "DSP0", 0x600001: "DSP1"}.get(c, hex(c))
        use[(k.split()[0], n)].append((where, r[0], k.split()[1], r[1]))
for key in sorted(use, key=lambda k: (k[0], k[1] if isinstance(k[1], int) else -1)):
    us = use[key]
    if "--all" in sys.argv:
        print(key, us)
    else:
        s = collections.Counter((w if w in ("DSP0", "DSP1") else "block", op) for w, _, op, _ in us)
        print(f"{key[0]:6} {str(key[1]):>4}: " + ", ".join(f"{w} {op} x{n}" for (w, op), n in sorted(s.items())))
