#!/usr/bin/env python3
"""DSP primitives (registry rows) that no graph in Blob 0 uses, and whether their on-chip code is reachable from
anything else: other rows' code addresses, and absolute CALL/JUMP targets in the ISA code.
Usage: deadcode.py <hxf/l6ia>"""
import collections
import re
import struct
import subprocess
import sys
from _common import pa, load, STOCK, HXTRA_SHARC
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "floor"))
import l6ia
import stage_bus_peek as sb
from stage_gate_key2 import table

path = sys.argv[1]
data, _, _, b0 = load(path)
e = l6ia.parse(data)[2]
e2 = data[e['payload_off']: e['payload_off'] + e['payload_len']]
w = list(struct.unpack('<%dI' % (len(e2) // 4), e2))
pm, dm = sb.view(w)
rows = []
for k in range(2256 // 8):
    a = sb.REG + 8 * k
    r = [dm.get(a + j, 0) for j in range(8)]
    if r[0]:
        rows.append((a, r))
used = collections.Counter()
for c in range(0x600000, 0x600000 + b0[0xf]):
    try:
        t = table(b0, c)
    except Exception:
        continue
    for r in t:
        used[r[6]] += 1
code_of = collections.defaultdict(list)
for a, r in rows:
    code_of[r[5]].append(r[0])
starts = sorted(code_of)
# absolute branch targets in the ISA code
dis = subprocess.run([sys.executable, "visa_dis.py", "--hxf", __import__("os").path.abspath(path), "--pm",
                      "0x8c100", "0x8ef86"], cwd=HXTRA_SHARC, capture_output=True, text=True).stdout
targets = collections.Counter(int(m, 16) for m in re.findall(r'(?:CALL|JUMP)\s+0x([0-9a-f]+)', dis))
print(f"{len(rows)} registry rows, {sum(1 for a, r in rows if used[r[0]])} used by a graph")
for a, r in rows:
    if used[r[0]]:
        continue
    c = r[5]
    nxt = next((s for s in starts if s > c), None)
    others = [hex(i) for i in code_of[c] if i != r[0]]
    other_used = [i for i in code_of[c] if used[i]]
    inside = {hex(t): n for t, n in targets.items() if nxt and c <= t < nxt}
    print(f"id {r[0]:#06x} row {a:#x} code {c:#x}..{nxt:#x} ({(nxt or c) - c} instr) DM {r[6]} PM {r[7]}"
          f"{' shared with ' + str(others) if others else ''}{' (shared code USED)' if other_used else ''}"
          f" branch targets inside: {inside}")
