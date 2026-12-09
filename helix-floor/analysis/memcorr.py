#!/usr/bin/env python3
"""Each model's block memory (sum of its composite's member DM/PM) next to its Entry 0 Table 1 / Table 2 rows.
Usage: memcorr.py <hxf/l6ia> [model names...]"""
import sys, struct, os
from _common import pa, t2
import stage_main as smain
from stage_gate_key2 import table, header
data,_=pa.load_l6ia_from_any(sys.argv[1]); e5=pa.get_entry_swapped(data,5); w=list(struct.unpack('<%dI'%(len(e5)//4),e5))
dirs=t2.directory(w); l0,o0=dirs[0]; b0=w[o0:o0+l0]
db=pa.parse_entry3_full(pa.get_entry_swapped(data,4))
im=smain.Image(pa.get_entry_swapped(data,0))
tab=im.u32(smain.TAB2_BASE_PTR); n=pa._decode_thumb_movw(im.rd(smain.TAB2_CNT_INSN,4))[1]
t2rows={}
for i in range(n):
    r=struct.unpack('<11I',im.rd(tab+44*i,44)); t2rows[r[0]]=r
t1=im.u32(smain.TAB1_BASE_PTRS[0]); n1=pa._decode_thumb_movw(im.rd(smain.TAB1_CNT_INSN,4))[1]
t1rows={}
for i in range(n1):
    r=struct.unpack('<3I',im.rd(t1+12*i,12)); t1rows[r[0]]=r
names=sys.argv[2:]
for m in db['models']:
    if names and m['name'] not in names: continue
    ln,off=dirs[m['blob_index']]; b=w[off:off+ln]
    if not b or b[0] not in (3,4): continue
    comp=b[b[2]+1]
    try: t=table(b0,comp)
    except Exception: continue
    dm=sum(r[13] for r in t); pmm=sum(r[14] for r in t); x=sum(r[15] for r in t)
    print(m['name'][:34].ljust(34), hex(comp), "DM",dm,"PM",pmm,x, "T1",t1rows.get(m['words'][2]), "T2",[hex(v) for v in t2rows.get(m['words'][2],())])
