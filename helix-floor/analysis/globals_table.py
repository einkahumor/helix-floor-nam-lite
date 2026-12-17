"""Global Settings: the Floor's whole menu as a table, read from the stock firmware (3.80.0).

For each category's page table (globals_pages.py): the id, its label, type, default and range from
the limits function (globals_limits.py), and option names from the value formatter
(globals_names.py). Ids 150-164 (the I/O store) take type, default, range and names from the
HD2_AppDSP0 / HD2_AppDSP1 model parameters instead. Prints one row per menu item:

    category | page | knob | id | label | type | default | values or range | source

This is how fretwire's Helix Floor settings table was made. Read-only.
"""
import sys, struct
from globals_limits import limits, im, u16, u32, STOCK
from _common import pa
from globals_names import tg, md as MD, s_at

# Formatter cases that don't load their option table in the usual first six instructions: the
# address of the instruction that loads it. Tap Tempo Pitch (65) branches to shared code first.
TABLE_LOAD = {65: 0x28095072}

data,_ = pa.load_l6ia_from_any(STOCK)
e = pa.parse_entry3_full(pa.get_entry_swapped(data,4))
P = {}
for mn in ('HD2_AppDSP0','HD2_AppDSP1'):
    for p in pa.find_model(e, mn)['params']: P[(mn, p['name'])] = p
def ival(f): return struct.unpack('<i', struct.pack('<f', f))[0]
IO = {150:('HD2_AppDSP0','micLowCut','Mic In Low Cut'),153:('HD2_AppDSP0','usbInGain0_1','USB In 1/2 Trim'),
      156:('HD2_AppDSP1','masterVolSelect','Volume Knob Controls'),158:('HD2_AppDSP1','phonesSelect','Headphones Monitor'),
      159:('HD2_AppDSP1','usbOutSelect','USB In 1/2 Destination'),160:('HD2_AppDSP1','usb6ReampSelect','Re-amp Src (USB 7)'),
      161:('HD2_AppDSP1','usb7ReampSelect','Re-amp Src (USB 8)'),164:('HD2_AppDSP1','spdifOutVolume','Digital Out Level')}
def lab(i):
    b = im.rd(0x28097c58 + 27*i, 27); return b.split(b'\0')[0].decode('latin1').replace('\n',' ')
cats = [("Ins/Outs",0x280c3e2c,4),("Preferences",0x280c3e8c,2),("MIDI/Tempo",0x280c3e5c,2),("Footswitches",0x280c3e20,1),("EXP Pedals",0x280c3e14,1),("Displays",0x280c3e08,1)]
T = {1:'switch',2:'int',3:'float'}
rows=[]
for name,a,pages in cats:
    for k in range(pages*6):
        i = u16(a+2*k)
        if i == 0x17e or i > 0xca: continue
        pg, kn = k//6+1, k%6+1
        if i in IO:
            mn,key,lb = IO[i]; p = P[(mn,key)]
            if p['type']==2:
                lo,hi,df = ival(p['min']),ival(p['max']),ival(p['default'])
                names = {kk:v for kk,v in p['meta'].items() if kk.isdigit()}
                rng = ', '.join(f"{kk} {v}" for kk,v in sorted(names.items(), key=lambda x:int(x[0]))) or f"{lo}..{hi}"
            else:
                lo,hi,df = p['min'],p['max'],p['default']; rng=f"{lo:g}..{hi:g}"
            rows.append((name,pg,kn,i,lb,T[p['type']],df,rng,f"{mn}.{key}"))
        else:
            L = limits(i)
            if isinstance(L, tuple): rows.append((name,pg,kn,i,lab(i),'?','?','?','limits elsewhere')); continue
            fmt = (lambda v: f"{v:g}") if L['type']==3 else str
            rng = f"{fmt(L['min'])}..{fmt(L['max'])}"
            if L['type'] in (1,2):
                ca = tg[i]; base = None
                ins = list(MD.disasm(im.rd(ca, 24), ca))
                pat = [x.mnemonic.split('.')[0] for x in ins[:6]]
                if pat[:5] == ['ldrb','cmp','bne','ldr','ldr'] and ins[5].op_str == 'r3, r3, r3, lsl #2':
                    base = u32(((ins[4].address + 4) & ~3) + ins[4].operands[1].mem.disp)
                if base is None and i in TABLE_LOAD:
                    base = u32(((TABLE_LOAD[i] + 4) & ~3) + 0x1fc)
                if base:
                    rng = ', '.join(f"{v} {s_at(base + 20*v)}" for v in range(L['min'], L['max'] + 1))
                else: rng += ' (formatted)'
            rows.append((name,pg,kn,i,lab(i),T.get(L['type'],L['type']),fmt(L['default']),rng,''))
for r in rows: print(' | '.join(str(x) for x in r))
