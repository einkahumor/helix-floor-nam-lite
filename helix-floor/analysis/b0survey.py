#!/usr/bin/env python3
"""Survey every Blob 0 composite: header word 1 vs the buffer count, and in-place members that follow a
no-input writer. Usage: b0survey.py <hxf/l6ia>"""
import sys, struct, os, collections
from _common import pa, t2
from stage_gate_key2 import table, header
data,_=pa.load_l6ia_from_any(sys.argv[1]); e5=pa.get_entry_swapped(data,5); w=list(struct.unpack('<%dI'%(len(e5)//4),e5))
l0,o0=t2.directory(w)[0]; b0=w[o0:o0+l0]
io=lambda r,k:[b0[r[k+1]+j] for j in range(r[k])]
ok=bad=0; badl=[]; inplace_after_src=collections.Counter(); multiw=0; ex=[]
for c in range(0x600000,0x600000+b0[0xf]):
    try: h=header(b0,c)[1]; t=table(b0,c)
    except Exception: continue
    if not t: continue
    bufs=set()
    for r in t: bufs|=set(io(r,7))|set(io(r,9))
    n=max(bufs)+1 if bufs else 0
    if h[1]==n: ok+=1
    else: bad+=1; badl.append((hex(c),h[1],n))
    # multiple writers to a buffer, followed by in-place on it
    writers=collections.defaultdict(list)
    for r in t:
        for b in io(r,9): writers[b].append(r[0])
    for r in t:
        i,o=io(r,7),io(r,9)
        if len(i)==1 and i==o:
            prior=[x for x in writers[i[0]] if x<r[0]]
            srcs=[x for x in prior if not io(t[x],7) and t[x][4]==0]
            if srcs and len(ex)<10: ex.append((hex(c),r[0],hex(r[6]),"prior writers",prior,"sources",srcs))
            if srcs: inplace_after_src[hex(r[6])]+=1
print("word1==buffer count:",ok,"else",bad,badl[:10])
print("in-place members after a no-input writer:",inplace_after_src.most_common(10)); [print(e) for e in ex]
