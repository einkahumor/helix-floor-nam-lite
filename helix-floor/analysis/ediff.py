#!/usr/bin/env python3
"""What differs between two builds: entries, Entry 5 blobs, Blob 0 composites (the gate's members in full).
Usage: ediff.py <a.hxf> <b.hxf>"""
import sys
from _common import pa, load
from stage_gate_key2 import table, init_list, GATE

a, wa, da, b0a = load(sys.argv[1])
b, wb, db, b0b = load(sys.argv[2])
for j in range(16):
    try:
        x, y = pa.get_entry_swapped(a, j), pa.get_entry_swapped(b, j)
    except IndexError:
        break
    print("entry", j, "same" if x == y else f"DIFF len {len(x)} {len(y)}")
for k in range(min(len(da), len(db))):
    if wa[da[k][1]:da[k][1] + da[k][0]] != wb[db[k][1]:db[k][1] + db[k][0]]:
        print("blob", k, "differs")
for g in range(0x600000, 0x600000 + 300):
    try:
        ta, tb = table(b0a, g), table(b0b, g)
    except Exception:
        continue
    if g == GATE:
        for r, s in zip(ta, tb):
            print(r[:6], hex(r[6]), r[7:], init_list(b0a, r)); print(s[:6], hex(s[6]), s[7:], init_list(b0b, s))
        continue
    if [r[6:] for r in ta] != [r[6:] for r in tb] or \
            [init_list(b0a, r) for r in ta] != [init_list(b0b, r) for r in tb]:
        print("composite", hex(g), "differs")
