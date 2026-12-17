"""Global Settings: option names from the firmware's value formatter.

The formatter 0x280941c0 switches on the setting id through a halfword table at 0x280941ec; most
cases load the address of a table of 20-byte option strings. `strings(id)` lists the strings each
case loads; globals_table.py reads the option tables in full. Read-only.

    globals_names.py <id...>
"""
import sys, struct, re
from globals_limits import im, u16, u32, md
base = 0x280941ec
tg = {i: base + 2*u16(base + 2*i) for i in range(0x17e)}
starts = sorted(set(tg.values()))
def s_at(a):
    try: b = im.rd(a, 40)
    except Exception: return None
    m = re.match(rb'[\x20-\x7e\n]{1,39}\x00', b)
    return m.group()[:-1].decode() if m else None
def strings(i):
    a = tg[i]; end = next((x for x in starts if x > a), a + 0x200)
    out = []
    for ins in md.disasm(im.rd(a, min(end - a, 0x400)), a):
        for op in ins.operands:
            if op.type == 3 and md.reg_name(op.mem.base) == 'pc':   # literal load
                la = ((ins.address + 4) & ~3) + op.mem.disp
                v = u32(la); s = s_at(v)
                if s is not None: out.append(s)
        if ins.mnemonic in ('adr',):
            s = s_at(((ins.address + 4) & ~3) + ins.operands[1].imm)
            if s: out.append(s)
    return hex(a), out
if __name__ == '__main__':
    for a in sys.argv[1:]:
        print(a, strings(int(a, 0)))
