#!/usr/bin/env python3
"""Build 6 (docs/GATE_KEY_TEST6.md): any number of DI-keyed Hard Gates per DSP.

Runs after stage_gate_key2.py (build 3). Two new primitives on unused registry ids, each a
3-instruction wrapper (on chip, 48-bit) around the stock mono bus code, which it calls unchanged:
  Peek      0x12e  CALL read; B1 = B2; JUMP write      the block gets the bus, the bus keeps it
  Overwrite 0x100  B2 = scratch; CALL read; JUMP write  the bus = exactly this cycle's input
and three member type ids change (no other graph change):
  DSP0 system graph, the bus 8 writer   0x25e6 -> Overwrite
  DSP1 system graph, the bus 8 writer   0x25e6 -> Overwrite
  Hard Gate Mono member 2 (bus 8 read)  0x2618 -> Peek

usage: stage_bus_peek.py <in.l6ia> <out.l6ia>
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "sharc"))
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
import sasm  # noqa: E402
import ssim  # noqa: E402
import stage_phones_ret34b as t2  # noqa: E402
from stage_slots import GRAPHS  # noqa: E402
from stage_gate_key2 import table, init_list, header, GATE, DSP0, DSP1, BUS, MONO_W, MONO_R, G_RD  # noqa: E402
from stage_kernel import E2_MAX  # noqa: E402
import nam_floor5  # noqa: E402

E_MAIN, E_COPY, E_DSP, E_GL = 0, 1, 2, 5
READ, WRITE = 0x8d93b, 0x8dc1f
STOCK_CRC = {READ: 0xaae0a63f, WRITE: 0xe7aaa805}        # their 24 instructions, stock 3.80.0
REG = 0x200000
PEEK, OVW = 0x12e, 0x100
PEEK_REC, OVW_REC = 0x200090, 0x2000d8
STOCK_RECS = {PEEK_REC: [0x12e, 0x60c266, 0x0, 0x60c2b1, 0x60c207, 0x8cf3d, 0x9, 0x4],
              OVW_REC: [0x100, 0x60d0cf, 0x0, 0x0, 0x60cf7d, 0x8d0a5, 0x7, 0x4],
              0x200310: [0x2618, 0x610f2e, 0x0, 0x0, 0x610f15, READ, 0x1, 0x0],
              0x2003d8: [0x25e6, 0x611b68, 0x0, 0x0, 0x611b4f, WRITE, 0x1, 0x0]}
NW3 = 0xE0000
PEEK_NW, OVW_NW, SCR, SCR_N = 0xe7e66, 0xe6732, 0xe6738, 16       # normal words (R1, R2, R2)
CODE_NW = 6                                                        # 3 instructions -> 6 normal words
OWN = [(PEEK_NW, PEEK_NW + CODE_NW), (OVW_NW, OVW_NW + CODE_NW), (SCR, SCR + SCR_N)]
ENTRY_TAGS_NW = {5: lambda c: ((c + 1) & ~1) * 3 // 2, 4: lambda c: c, 3: lambda c: (c + 1) // 2,
                 6: lambda c: c * 2, 0: lambda c: 384, 10: lambda c: c, 9: lambda c: c}


def pm_addr(nw):
    assert (nw - NW3) % 3 == 0
    return NW3 + (nw - NW3) * 2 // 3


SRC = f"""
.section pm {pm_addr(PEEK_NW):#x}
PEEK:   CALL {READ:#x};          // stock read: bus -> the block's buffer (I2), bus zeroed
        B1 = B2;                 // the write's input = that buffer
        JUMP {WRITE:#x};         // stock write adds it back onto the empty bus; its RTS returns
.section pm {pm_addr(OVW_NW):#x}
OVW:    B2 = {SCR:#x};           // drain the bus into our scratch
        CALL {READ:#x};
        JUMP {WRITE:#x};         // bus = 0 + this cycle's input
"""


# ---------------------------------------------------------------- Entry 2 (the LDR stream)
def blocks(w):
    """[(word index, tag, count, addr)] up to FINAL_INIT, and FINAL_INIT's index."""
    out, i = [], 384
    while i + 3 <= len(w):
        tag, cnt, addr = w[i:i + 3]
        if tag == 0:
            return out, i
        out.append((i, tag, cnt, addr))
        i += 3 + ENTRY_TAGS_NW.get(tag, lambda c: 0)(cnt)
    raise AssertionError("no FINAL_INIT")


def view(w):
    """The PM and DM the stream leaves (later blocks win), as the e2 decoders elsewhere."""
    pm, dm = {}, {}
    bl, _ = blocks(w)
    for i, tag, cnt, addr in bl:
        body = w[i + 3: i + 3 + ENTRY_TAGS_NW.get(tag, lambda c: 0)(cnt)]
        if tag == 5:
            raw = struct.pack('<%dI' % len(body), *body)
            for k in range(cnt):
                pm[addr + k] = int.from_bytes(raw[6 * k: 6 * k + 6], 'little')
        elif tag == 4:
            for k in range(cnt):
                dm[addr + k] = body[k]
        elif tag == 1:
            for k in range(cnt):
                dm[addr + k] = 0
    return pm, dm


def spans_nw(tag, cnt, addr):
    """Normal-word ranges a block may touch (every reading of its address, to be safe)."""
    if tag == 5:
        base = addr & ~0x1ffff
        a = base + (addr - base) * 3 // 2
        return [(a, a + -(-(cnt + (cnt & 1)) * 3 // 2))]
    if tag == 3:
        return [(addr // 2, (addr + cnt + 1) // 2), (addr, addr + cnt)]
    if tag == 6:
        return [(2 * addr, 2 * addr + 2 * cnt), (addr, addr + 2 * cnt)]
    return [(addr, addr + cnt)]


def overlaps(spans, own):
    return [(a, b) for a, b in spans for x, y in own if a < y and x < b]


def kernel_free():
    """The free list the kernel layout leaves, and its sections (to match against the image)."""
    asm, lay = nam_floor5.build(tables_base=0x300000)      # (tables_base only places DDR2 tables)
    secs, _ = sasm.assemble(asm, "nam_floor5.asm")
    return {k: tuple(v) for k, v in lay.rg.free.items()}, secs


def apply_e2(e2):
    w = list(struct.unpack('<%dI' % (len(e2) // 4), e2))
    pm, dm = view(w)
    for a, crc in STOCK_CRC.items():
        got = zlib.crc32(b"".join(pm[a + k].to_bytes(6, 'little') for k in range(24)))
        assert got == crc, f"the stock bus code at {a:#x} is not stock"
    for a, rec in STOCK_RECS.items():
        assert [dm.get(a + k) for k in range(8)] == rec, f"registry row at {a:#x} is not stock"
    ids = [dm.get(REG + 8 * k) for k in range(2256 // 8)]
    assert ids.count(PEEK) == 1 and ids.count(OVW) == 1
    # room: inside the kernel's free list, and no loaded block touches it
    free, ksecs = kernel_free()
    for a, b in OWN:
        assert any(x <= a and b <= y for x, y in free.values()), f"{a:#x}..{b:#x} not in the kernel's free list {free}"
    bl, fin = blocks(w)
    # A zero fill (tag 1) under our words is fine if kernel data already lies inside it too (stock's
    # 0xe41de..0xe729a over heap b's old tail: the kernel's R2 data sits in it, later blocks win).
    kdm = [s.addr for s in ksecs if s.kind == "dm" and s.addr < 0x200000]
    hit, zero_ok = [], []
    for i, tag, cnt, addr in bl:
        for a, b in overlaps(spans_nw(tag, cnt, addr), OWN):
            (zero_ok if tag == 1 and any(addr <= k < addr + cnt for k in kdm) else hit).append((hex(a), hex(b)))
    assert not hit, f"loaded blocks over our words: {hit}"
    assert len(zero_ok) <= 2, zero_ok
    for s in ksecs:                       # the layout we checked is the one in the image: every kernel section's
        if s.kind == "pm":                # words are loaded there (their values depend on where Blob 0 ended then)
            assert all(s.addr + k in pm for k in range(len(s.words))), f"no kernel code at {s.addr:#x}"
        elif s.addr < 0x200000:
            assert all(s.addr + k in dm for k in range(len(s.words))), f"no kernel data at {s.addr:#x}"
    secs, syms = sasm.assemble(SRC, "bus_peek.asm")
    ldr, code = [], {}
    for s in secs:
        assert s.kind == "pm" and len(s.words) == 3
        ldr += pa.pack_init_l48(s.addr, s.words)
        code.update({s.addr + k: x for k, x in enumerate(s.words)})
    recs = {PEEK_REC: [PEEK] + STOCK_RECS[0x200310][1:5] + [syms["PEEK"]] + STOCK_RECS[0x200310][6:],
            OVW_REC: [OVW] + STOCK_RECS[0x2003d8][1:5] + [syms["OVW"]] + STOCK_RECS[0x2003d8][6:]}
    for a, rec in recs.items():
        ldr += pa.pack_init_l32(a, rec)
    w2 = w[:fin] + ldr + w[fin:]
    new = struct.pack('<%dI' % len(w2), *w2)
    assert len(new) <= E2_MAX, f"Entry 2 {len(new):#x} > {E2_MAX:#x}"
    assert w2[:fin] == w[:fin] and w2[fin + len(ldr):] == w[fin:]
    return new, syms, recs, len(e2), len(new)


# ---------------------------------------------------------------- Entry 5 (Blob 0)
def bus8_members(b0):
    """Every member anywhere in Blob 0 with bus BUS's init list and a mono bus primitive (old or new)."""
    out = []
    n = b0[0xf]
    for comp in range(0x600000, 0x600000 + n):
        try:
            t = table(b0, comp)
        except IndexError:
            continue
        for k, m in enumerate(t):
            if m[4] == 0 and m[6] in (MONO_W, MONO_R, PEEK, OVW) and init_list(b0, m) == [1, BUS]:
                out.append((comp, k, m[6]))
    return out


def users_of(b0, ids):
    out = []
    for comp in range(0x600000, 0x600000 + b0[0xf]):
        try:
            t = table(b0, comp)
        except IndexError:
            continue
        out += [(comp, k) for k, m in enumerate(t) if m[4] == 0 and m[6] in ids]
    return out


def apply_e5(e5):
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    l0, o0 = t2.directory(w)[0]
    b0 = w[o0: o0 + l0]
    assert not users_of(b0, (PEEK, OVW)), "the new ids are already used"
    before = sorted(bus8_members(b0))
    writers = [(c, k) for c, k, t in before if t == MONO_W]
    readers = [(c, k) for c, k, t in before if t == MONO_R]
    assert len(writers) == 2 and {c for c, _ in writers} == {DSP0, DSP1}, f"bus {BUS} writers: {writers}"
    assert readers == [(GATE, G_RD)], f"bus {BUS} readers: {readers}"
    nb = list(b0)
    changes = [(c, k, MONO_W, OVW) for c, k in writers] + [(GATE, G_RD, MONO_R, PEEK)]
    for comp, k, old, new in changes:
        _, h = header(b0, comp)
        at = h[3] + 20 * k + 6
        assert nb[at] == old
        nb[at] = new
    diff = [i for i in range(l0) if nb[i] != b0[i]]
    assert len(diff) == 3
    after = sorted(bus8_members(nb))
    assert [(c, k) for c, k, _ in after] == [(c, k) for c, k, _ in before]
    assert sorted(users_of(nb, (MONO_W,))) == sorted(set(users_of(b0, (MONO_W,))) - set(writers))
    out = w[:o0] + nb + w[o0 + l0:]
    return struct.pack('<%dI' % len(out), *out), changes


# ---------------------------------------------------------------- simulator, on the built Entry 2
def simulate(e2_new, syms, recs):
    w = list(struct.unpack('<%dI' % (len(e2_new) // 4), e2_new))
    pm, dm = view(w)
    peek, ovw = dm[PEEK_REC + 5], dm[OVW_REC + 5]
    assert (peek, ovw) == (syms["PEEK"], syms["OVW"])
    assert [dm[PEEK_REC + k] for k in range(8)] == recs[PEEK_REC]
    f2b = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
    b2f = lambda b: struct.unpack('<f', struct.pack('<I', b))[0]
    bus = 0xe7012 + 16 * BUS
    state, inp = 0x10000, 0x10100
    mem = dict(dm)
    mem[state] = BUS
    for k in range(16 * 12):
        mem[0xe7012 + k] = 0
    allowed_common = {0xe3d32, 0xe3e02}

    def run(entry, mem, out):
        s = ssim.Sim()
        s.pm.update(pm)
        s.dm.update(mem)
        for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)):
            s.set(0x20 + k, v)
        s.set(0x16, 0x9000)
        s.set(0x17, 0x9000)
        s.set(0x40, state)
        s.set(0x41, inp)
        s.set(0x42, out)
        ws, wr0 = [], s.wr
        s.wr = lambda a, v: (ws.append(a & 0xffffffff), wr0(a, v))[1]
        n = s.call(entry, limit=10000)
        return s.dm, set(ws), n

    rd = lambda m, a: [b2f(m.get(a + k, 0)) for k in range(16)]
    n_ins = set()
    for cyc in range(4):
        g = [((cyc * 37 + k * 11) % 23 - 11) / 13.0 for k in range(16)]
        for k, x in enumerate(g):
            mem[inp + k] = f2b(x)
        g = rd(mem, inp)
        mem, ws, n = run(ovw, mem, 0x10f00)
        n_ins.add(n)
        assert rd(mem, bus) == g, f"cycle {cyc}: Overwrite"
        assert ws <= set(range(bus, bus + 16)) | set(range(SCR, SCR + 16)) | allowed_common, "Overwrite wrote elsewhere"
        for gate in range(3):
            out = 0x10200 + 0x40 * gate
            mem, ws, n = run(peek, mem, out)
            n_ins.add(n)
            assert rd(mem, out) == g, f"cycle {cyc}: gate {gate}'s key"
            assert rd(mem, bus) == g, f"cycle {cyc}: gate {gate} changed the bus"
            assert ws <= set(range(bus, bus + 16)) | set(range(out, out + 16)) | allowed_common, "Peek wrote elsewhere"
    for _ in range(40):
        mem, _, _ = run(ovw, mem, 0x10f00)
    assert rd(mem, bus) == g, "Overwrite builds up"
    m2 = dict(mem)
    m2[state] = 12
    for e in (ovw, peek):
        _, ws, _ = run(e, m2, 0x10200)
        assert not ws, "a bus number past the count wrote something"
    return max(n_ins)


def main():
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")]
    data, _ = pa.load_l6ia_from_any(src)
    ents = l6ia.parse(data)
    e2 = data[ents[E_DSP]['payload_off']: ents[E_DSP]['payload_off'] + ents[E_DSP]['payload_len']]
    new2, syms, recs, n_old, n_new = apply_e2(e2)
    n_ins = simulate(new2, syms, recs)
    new5, changes = apply_e5(pa.get_entry_swapped(data, E_GL))
    img, _, _ = l6ia.rebuild_archive(data, {E_DSP: l6ia.swap32(new2), E_GL: new5})
    for k in range(16):
        if k in (E_DSP, E_GL):
            continue
        try:
            a, b = pa.get_entry_swapped(img, k), pa.get_entry_swapped(data, k)
        except IndexError:
            break
        if k == E_MAIN:
            assert len(a) == len(b) and a[:8] == b[:8] and a[12:] == b[12:], "Entry 0 changed"
        else:
            assert a == b, f"Entry {k} changed"
    e = l6ia.parse(img)[E_DSP]
    assert img[e['payload_off']: e['payload_off'] + e['payload_len']] == new2
    assert pa.get_entry_swapped(img, E_GL) == new5
    open(dst, "wb").write(img)
    print(f"bus-peek: Peek {PEEK:#x} @ {syms['PEEK']:#x} (R1 {PEEK_NW:#x}), Overwrite {OVW:#x} @ {syms['OVW']:#x} "
          f"(R2 {OVW_NW:#x}), scratch {SCR:#x}..{SCR + SCR_N:#x}; registry rows {PEEK_REC:#x}, {OVW_REC:#x}")
    print("bus-peek: " + "; ".join(f"{c:#x} member {k}: {o:#x} -> {n:#x}" for c, k, o, n in changes))
    print(f"bus-peek: simulator on the built Entry 2 PASS (Overwrite, 3 Peeks x 4 cycles, no build-up, "
          f"bad bus number; at most {n_ins} instructions a call)")
    print(f"Entry 2: {n_old:#x} -> {n_new:#x} bytes ({E2_MAX - n_new} spare)")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
