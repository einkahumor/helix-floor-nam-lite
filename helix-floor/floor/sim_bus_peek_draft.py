"""Build 6 draft: Peek / Overwrite wrappers around the stock mono bus code, in ssim."""
import os, sys, pickle, struct, random
# hxtra checkout next to this repo (or set HXTRA)
_HX = os.environ.get("HXTRA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../hxtra"))
sys.path.insert(0, os.path.join(_HX, "tools/sharc"))
import ssim, sasm
pm, dm, recs = pickle.load(open(sys.argv[1], "rb"))
READ, WRITE = recs[0x2618][5], recs[0x25e6][5]
assert (READ, WRITE) == (0x8d93b, 0x8dc1f)
NW3 = 0xE0000
pmaddr = lambda nw: NW3 + (nw - NW3) * 2 // 3
PEEK_NW, OVW_NW, SCR = 0xe7e66, 0xe6732, 0xe6738      # R1, R2, R2 (after OVW's 6 words)
assert (PEEK_NW - NW3) % 3 == 0 and (OVW_NW - NW3) % 3 == 0
SRC = f"""
.section pm {pmaddr(PEEK_NW):#x}
PEEK:   CALL {READ:#x};          // stock read: bus -> output (I2), bus zeroed
        B1 = B2;                 // the write's input = that output
        JUMP {WRITE:#x};         // stock write: adds it back to the empty bus; its RTS returns
.section pm {pmaddr(OVW_NW):#x}
OVW:    B2 = {SCR:#x};           // drain into our scratch
        CALL {READ:#x};
        JUMP {WRITE:#x};         // bus = 0 + input
"""
secs, syms = sasm.assemble(SRC, "gk6.asm")
code = {}
for s in secs:
    for k, w in enumerate(s.words): code[s.addr + k] = w
print({n: hex(a) for n, a in syms.items()}, {hex(a): f"{w:012x}" for a, w in code.items()})
f2b = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
b2f = lambda b: struct.unpack('<f', struct.pack('<I', b))[0]
BUS = 0xe7012 + 16 * 8
STATE, IN, OUT = 0x10000, 0x10100, 0x10200
mem = dict(dm); mem[STATE] = 8
for k in range(16 * 12): mem[0xe7012 + k] = 0          # the read's init clears every mono bus
def run(entry, mem, inbuf=None, outbuf=OUT):
    s = ssim.Sim(); s.pm.update(pm); s.pm.update(code); s.dm.update(mem)
    for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)): s.set(0x20 + k, v)
    s.set(0x16, 0x9000); s.set(0x17, 0x9000)
    s.set(0x40, STATE); s.set(0x41, inbuf or IN); s.set(0x42, outbuf)     # B0/B1/B2 (and I) as the dispatcher sets them
    ws = []; wr0 = s.wr
    s.wr = lambda a, v: (ws.append(a & 0xffffffff), wr0(a, v))[1]
    n = s.call(entry, limit=10000)
    return s.dm, set(ws), n
bus = lambda m: [round(b2f(m.get(BUS + k, 0)), 3) for k in range(16)]
def put(m, base, xs):
    for k, x in enumerate(xs): m[base + k] = f2b(x)
ok = True
def check(tag, got, want):
    global ok
    good = got == [round(x, 3) for x in want]; ok &= good
    print(("PASS " if good else "FAIL ") + tag, "" if good else (got, want))
random.seed(6)
for cyc in range(3):
    g = [round(random.uniform(-1, 1), 3) for _ in range(16)]
    put(mem, IN, g)
    mem, ws, n = run(syms["OVW"], mem)                 # the system writer
    check(f"cycle {cyc}: Overwrite leaves exactly this cycle's guitar ({n} instr)", bus(mem), g)
    bad = {a for a in ws if not (BUS <= a < BUS + 16 or SCR <= a < SCR + 16 or a in (0xe3d32, 0xe3e02))}
    check(f"cycle {cyc}: Overwrite writes only bus 8, scratch, MODE1 saves", sorted(bad), [])
    for gate in range(3):                              # three DI-keyed gates on this DSP
        out = OUT + 0x40 * gate
        for k in range(16): mem[out + k] = f2b(-9.0)
        mem, ws, n = run(syms["PEEK"], mem, inbuf=0x10f00, outbuf=out)
        check(f"cycle {cyc}: gate {gate} key = guitar ({n} instr)", [round(b2f(mem[out + k]), 3) for k in range(16)], g)
        check(f"cycle {cyc}: gate {gate} leaves the bus as it was", bus(mem), g)
        bad = {a for a in ws if not (BUS <= a < BUS + 16 or out <= a < out + 16 or a in (0xe3d32, 0xe3e02))}
        check(f"cycle {cyc}: gate {gate} writes only bus 8, its buffer, MODE1 saves", sorted(bad), [])
# no reader for many cycles: no build-up
for cyc in range(50):
    put(mem, IN, [0.5] * 16); mem, _, _ = run(syms["OVW"], mem)
check("50 cycles with no reader: bus stays one block", bus(mem), [0.5] * 16)
# a bad state word (bus >= count) does nothing
m2 = dict(mem); m2[STATE] = 12
before = dict(m2); m2, ws, _ = run(syms["OVW"], m2)
check("Overwrite with bus 12 (out of range): no write at all", sorted(ws), [])
m2[STATE] = 12; m2, ws, _ = run(syms["PEEK"], m2)
check("Peek with bus 12: writes only the write's MODE1 save? none", sorted(ws), [])
print("ALL PASS" if ok else "SOME FAILED")
