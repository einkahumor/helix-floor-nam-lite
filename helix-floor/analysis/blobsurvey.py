#!/usr/bin/env python3
"""Survey every stock-layout model blob: parameter-map writer flags (1 member / 0 root port) and pin kinds
(1 param / 2 port), with examples. Usage: blobsurvey.py <hxf/l6ia>"""
import sys, struct, os, collections
from _common import pa, t2
import model_blob as mb, stage_phones_menu as pmenu
data,_=pa.load_l6ia_from_any(sys.argv[1]); e5=pa.get_entry_swapped(data,5); w=list(struct.unpack('<%dI'%(len(e5)//4),e5))
db=pa.parse_entry3_full(pa.get_entry_swapped(data,4)); names={m['blob_index']:m['name'] for m in db['models']}
flags=collections.Counter(); kinds=collections.Counter(); ex=[]
for k,(ln,off) in enumerate(t2.directory(w)):
    b=w[off:off+ln]
    if k==0 or not b or b[0] not in (3,4): continue
    try: x=mb.Blob.load(b)
    except AssertionError: continue
    if len(x.pm)<24: continue
    v=x.value
    for r in x.pins: kinds[(r[3], 'root' if v(r[0])==[0] else 'mem')]+=1
    try: nodes,_=pmenu.tables(x.pm)
    except Exception: continue
    for nd in nodes:
        if nd[3]==1 and nd[0] in x.map_refs:
            p=v(x.pm[nd[0]]); pid,fl=x.pm[nd[0]+1],x.pm[nd[0]+2]
            flags[(fl,'root' if p==[0] else 'mem')]+=1
            if fl!=1 and len(ex)<15: ex.append((names.get(k,k),p,pid,fl,x.pm[23],len(x.sub)))
            if fl!=1 and p==[0]: pass
    if any(r[3]==2 for r in x.pins) and len(ex)<40: ex.append(("PORTPINS",names.get(k,k),[(v(r[0]),r[1],r[3]) for r in x.pins if r[3]==2], x.pm[23], [ (v(a),v(c)) for a,c in x.sub]))
print(flags); print(kinds)
for e in ex: print(e)
