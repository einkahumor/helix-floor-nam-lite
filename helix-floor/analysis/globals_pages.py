"""Global Settings: dump the menu page tables, six setting ids per page (one per knob), with labels.

    globals_pages.py <address hex> <count>     e.g. 280c3e2c 24 for Ins/Outs

0x17e marks an empty knob. Labels come from the 27-byte label table at 0x28097c58. Read-only.
"""
import sys, struct
from _common import STOCK, main_image
im = main_image(STOCK)
def hw(a, n): return struct.unpack('<%dH' % n, im.rd(a, 2*n))
def lab(i):
    b = im.rd(0x28097c58 + 27*i, 27); return b.split(b'\0')[0].decode('latin1')
a0 = int(sys.argv[1], 16); n = int(sys.argv[2])
for k in range(0, n, 6):
    row = hw(a0 + 2*k, 6)
    print(f"{a0+2*k:08x}", ' '.join(f"{x:04x}" for x in row), ' | ', ' / '.join(lab(x).replace('\n',' ') if x <= 0xca else '-' for x in row))
