#!/usr/bin/env python3
"""Dump a model blob: tree, init records (pins), sub list, parameter-map nodes, D/E tables, map header.
Usage: blobdump.py [--model HD2_GateHardGateMono] <hxf/l6ia> [more files...]"""
import os
import sys
from _common import model_blob
import stage_phones_menu as pmenu

args = sys.argv[1:]
name = "HD2_GateHardGateMono"
if "--model" in args:
    i = args.index("--model"); name = args[i + 1]; del args[i:i + 2]
for p in args:
    x = model_blob(p, name); v = x.value; pm = x.pm
    print("==", os.path.basename(p), name)
    print(" tree", x.tree)
    print(" pins", [(v(a), pid, v(b), k) for a, pid, b, k in x.pins])
    print(" sub", [(v(a), v(b)) for a, b in x.sub])
    nodes, edges = pmenu.tables(pm)
    for k, nd in enumerate(nodes):
        d = pm[nd[0]:nd[0] + 4]
        if nd[0] in x.map_refs:
            d = [("ref", v(pm[nd[0]]))] + pm[nd[0] + 1:nd[0] + 3]
        print("  node", k, nd, "data", d)
    print(" edges", edges)
    print(" D", [pm[pm[6] + 4 * k:pm[6] + 4 * k + 4] for k in range(pm[21])])
    print(" E", [pm[pm[8] + 4 * k:pm[8] + 4 * k + 4] for k in range(pm[22])])
    print(" hdr", pm[:24], "len", len(pm))
