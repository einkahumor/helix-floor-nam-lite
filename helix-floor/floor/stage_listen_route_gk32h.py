#!/usr/bin/env python3
"""Key Listen Output routing, the DSP / model-database part (docs/KEY_LISTEN_TEST32.md, test build 32).
Runs after stage_key_listen.py (and stage_key_label.py); stage_main built hook R (listen_route_arm.py, LISTEN_ROUTE).

GK14..GK31: every Listen plays in the phones only (ListenRead 0x105 at DSP1 member 238, the headphone bus 10 read).
GK32: the Global Setting "Key Listen Output" (ID 74: 1 Phones, 2 1/4", 3 XLR, 4 Digital) also puts it on that output.
The phones always play Listen, as before; the other outputs only when Listen Output names them.

Entry 2 (DSP code, in key_listen's range 0x8ea06..0x8ea66 of stock primitives 0x20f / 0x105 / 0x104):
  ListenWrite (0x20f)       unchanged, same address.
  ListenOut (0x105) process: the stock stereo read of its bus (state word 0), then:
      bus 10 (the phones, member 238): where bus 11's flag is >= 0.5, both channels = bus 11's key; then bus 11 =
        DSP0's key / flag from the links (its input), for the next block (DSP1's gates add theirs on top first).
      bus 2 (1/4"), 3 (XLR), 4 / 5 (Digital): the same replacement, only when state word 1 (pid 2) is 2, 3, 4
        respectively (bus 5 counts as 4); bus 11 only read. Any other bus or value: the stock read alone.
    So bus 11 is reset by one member only (238), and every output sees the same key: DSP1's gates this block plus
    DSP0's from the block before (16 samples; only one Listen is ever On, GK24).
  ListenOut init: state word 1 = 0, then the stock stereo-read init (0x610f68).
  ListenOut control (pid R4, value at R8, state R12): pid 2 -> state word 1 (a float value is made int); then on
    to the stock control (0x610f4f: it sets pid 1 only and ignores pid 2).
  Registry row 0x200598 (0x105): init / control / process = ours, 2 DM words.
Entry 5, Blob 0, DSP1 (0x600001, still 245 members): members 123 (1/4", bus 2), 145 (XLR, bus 3), 167 / 182
  (Digital, buses 4 / 5): stock stereo read -> ListenOut; members 123 / 145 / 167 / 182 / 238: 2 DM words (+5).
Entry 5, blob 2 (HD2_AppDSP1): slot 55 `keyListenOutput`, an int input writing pid 2 of members 123, 145, 167, 182;
  default 1 (Phones). Init records: slot 55 = 1, pid 2 of the four = 1.
Entry 4: HD2_AppDSP1 parameter `keyListenOutput`, slot 55, int 1..4, default 1.
Entry 0: hook R's string-index placeholder = keyListenOutput's string index.

usage: stage_listen_route.py <in.l6ia> <out.l6ia> [--part=all|db|dsp]
  --part=db   (GK32B, bisect) the model database only: Entry 4 parameter + blob 2's map; Entry 0 / 2 / Blob 0 stock.
              The map writes pid 2 of the four stock reads (their control sets pid 1 only and ignores it).
  --part=dsp  (GK32C, bisect) the DSP only: Entry 2 code + Blob 0; nothing writes pid 2, so the four reads stay at 0
              (the stock read alone) and the phones' read works as in GK31.
  --part=dsp238 (GK32D, bisect of 32C) Entry 2 as 32C (ListenOut code, row 0x105 with our init / control, 2 DM
              words); Blob 0: only 238 (the phones) gets 2 DM words; the four output reads stay stock.
  --part=dspout (GK32E, bisect of 32C) Entry 2 as 32C but row 0x105 keeps the stock read's init / control
              (0x610f68 / 0x610f4f; ours unused); Blob 0 as 32C (the four outputs -> 0x105, five with 2 DM words).
  --part=dmonly (GK32G, bisect of 32F) GK31's Entry 2 code (ListenRead), only row 0x105's DM words 1 -> 2, and Blob 0:
              238's DM words 1 -> 2. Tests the memory change alone.
  --part=codeonly (GK32H, bisect of 32F) Entry 2's ListenOut code (as GK32F), row 0x105 with the stock read's
              init / control and 1 DM word (as GK31); Blob 0 stock (only 238 runs it). Tests the code alone.
  (--part=arm, GK32A, does not run this stage: hook R alone, its placeholder never matches, nothing is sent.)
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
import model_blob as mb  # noqa: E402
import stage_main as smain  # noqa: E402
import stage_phones_ret34b as t2  # noqa: E402
import stage_phones_menu as pmenu  # noqa: E402
import stage_key_listen as kl  # noqa: E402
import listen_route_arm as lr  # noqa: E402
from stage_model import BLOB0_CAP  # noqa: E402
from stage_slots import sums, GRAPHS  # noqa: E402
from stage_gate_key2 import table, header, init_list, DSP0, DSP1  # noqa: E402
from stage_bus_peek import view, blocks  # noqa: E402
from stage_kernel import E2_MAX  # noqa: E402

E_MAIN, E_COPY, E_DSP, E_DB, E_GL = 0, 1, 2, 4, 5
APP = "HD2_AppDSP1"
# ---- Entry 2
LO_ID, LO_REC = kl.LR_ID, kl.LR_REC                           # 0x105, row 0x200598
STOCK_INIT, STOCK_CTRL = 0x610F68, 0x610F4F                   # the stock stereo read's (VISA)
OLD_ROW = [LO_ID, STOCK_INIT, 0, 0, STOCK_CTRL, 0x8EA16, 1, 0]   # key_listen's ListenRead row
PID = 2
KEEP_104 = 0x8EA4E      # stock primitive 0x104's process code (to 0x8ea66) stays: GK32 overwrote it and did not boot
BUS_OUT = {2: 2, 3: 3, 4: 4, 5: 4}                            # output bus -> the Listen Output value that selects it
PHONES_BUS, LBUS = kl.HBUS, kl.LBUS
LW_SRC = kl.SRC.split("LR:")[0]                                # key_listen's ListenWrite, as built
SRC = LW_SRC + f"""
LO:     R4 = DM(0, I0);         // ListenOut: R4 = this read's bus, R5 = Listen Output (pid 2)
        R5 = DM(1, I0);
        CALL {kl.S_READ:#x};    // the stock read of the bus -> I2 (32 words: left 16, right 16), the bus zeroed
        I2 = B2;                // left at DM(0, I2), right at DM(16, I2); M6 = 1, M14 = 1 (C runtime)
        L2 = 0;
        B12 = {kl.LBUS_A:#x};   // bus 11: key 16, flag 16
        L12 = 0;
        R15 = 0.5;
        R3 = {PHONES_BUS};
        R2 = R4 - R3;           // R2 = 0: the phones (kept for after the loop)
        IF EQ JUMP lrep;
        R3 = 5;                 // Digital R (bus 5) counts as Digital (4)
        COMP(R4, R3);
        R3 = 4;
        IF EQ R4 = PASS R3;
        COMP(R5, R4);           // selected: Listen Output == this output's value (only 1/4", XLR, Digital run this)
        IF NE JUMP ldone;
lrep:   LCNTR = 16, DO ls1 UNTIL LCE;
        R1 = PM(16, I12);       // flag
        R0 = PM(I12, M14);      // key
        R7 = DM(0, I2);
        R6 = DM(16, I2);
        COMP(F1, F15);
        IF GE R7 = PASS R0;
        COMP(F1, F15);
        IF GE R6 = PASS R0;
        DM(16, I2) = R6;
ls1:    DM(I2, M6) = R7;
        R2 = PASS R2;           // the phones only: bus 11 = DSP0's feed from the links (I1: key 16, flag 16)
        IF NE JUMP ldone;
        L1 = 0;
        I12 = B12;
        LCNTR = 32, DO lp1 UNTIL LCE;
        R5 = DM(I1, M6);
lp1:    PM(I12, M14) = R5;
ldone:  RTS (LR);
LC:     R2 = {PID};             // control (pid R4, the value at R8, the state R12), a C function
        COMP(R4, R2);
        IF NE JUMP {STOCK_CTRL:#x};
        I4 = R8;
        R2 = DM(0, I4);
        R1 = 0x3F000000;        // a float (>= 0.5) is made int
        COMPU(R2, R1);
        IF LT JUMP lc1;
        R2 = FIX F2;
lc1:    I4 = R12;
        I4 = DM(0, I4);         // the state's words
        DM(1, I4) = R2;
        JUMP {STOCK_CTRL:#x};   // it ignores pid 2 and returns
LI:     I4 = R4;                // init (the state R4), a C function: state word 1 = 0, then the stock init
        I4 = DM(0, I4);
        R8 = 0;
        DM(1, I4) = R8;
        JUMP {STOCK_INIT:#x};
"""
# ---- Entry 5
SW = {123: 2, 145: 3, 167: 4, 182: 5}                         # DSP1 member -> its bus (stock stereo reads)
D1_RD = kl.D1_RD                                               # 238: the phones (ListenRead since GK14)
D1_N = kl.D1_N
DM_NEW = 2
SLOT, NAME, STATE = 55, "keyListenOutput", "keyListenOutputState"
MIN, MAX, DEFAULT = 1, 4, 1
TYPE_INT = 2
TMPL_IN_SLOT = 44                                              # phonesSelect's int input (node template)
INT_INPUT_OP, WRITE_OP = 11, 1


# ---------------------------------------------------------------- Entry 2
def old_code():
    secs, syms = sasm.assemble(kl.SRC, "key_listen.asm")
    (s,) = secs
    return s, syms


def apply_e2(e2):
    w = list(struct.unpack('<%dI' % (len(e2) // 4), e2))
    pm, dm = view(w)
    s_old, syms_old = old_code()
    assert syms_old["LR"] == OLD_ROW[5]
    assert [pm[s_old.addr + k] for k in range(len(s_old.words))] == list(s_old.words), "key_listen's code is not there"
    assert [dm[LO_REC + k] for k in range(8)] == OLD_ROW, "the ListenRead row is not key_listen's"
    secs, syms = sasm.assemble(SRC, "listen_route.asm")
    (s,) = secs
    assert s.kind == "pm" and s.addr == kl.DEAD_LO and s.addr + len(s.words) <= KEEP_104, \
        f"the code does not fit: {len(s.words)} of {KEEP_104 - kl.DEAD_LO}"
    assert list(s.words[:syms_old["LR"] - kl.DEAD_LO]) == list(s_old.words[:syms_old["LR"] - kl.DEAD_LO]), \
        "ListenWrite changed"
    assert syms["LW"] == syms_old["LW"]
    old_pm_blk, new_pm_blk = pa.pack_init_l48(s_old.addr, s_old.words), pa.pack_init_l48(s.addr, s.words)
    old_row_blk = pa.pack_init_l32(LO_REC, OLD_ROW)
    row = [LO_ID, syms["LI"], 0, 0, syms["LC"], syms["LO"], DM_NEW, 0]
    new_row_blk = pa.pack_init_l32(LO_REC, row)
    bl, fin = blocks(w)
    hits = {}
    for i, tag, cnt, addr in bl:
        for name, blk in (("code", old_pm_blk), ("row", old_row_blk)):
            if w[i: i + len(blk)] == blk:
                hits.setdefault(name, []).append(i)
    assert len(hits.get("code", [])) == 1 and len(hits.get("row", [])) == 1, f"key_listen's blocks: {hits}"
    ic, ir = hits["code"][0], hits["row"][0]
    w2 = list(w)
    for i, old, new in sorted(((ic, old_pm_blk, new_pm_blk), (ir, old_row_blk, new_row_blk)), reverse=True):
        w2[i: i + len(old)] = new
    new = struct.pack('<%dI' % len(w2), *w2)
    assert len(new) <= E2_MAX, f"Entry 2 {len(new):#x} > {E2_MAX:#x}"
    pm2, dm2 = view(w2)
    assert [pm2[s.addr + k] for k in range(len(s.words))] == list(s.words) and [dm2[LO_REC + k] for k in range(8)] == row
    for a in set(pm) | set(pm2):                               # nothing else in PM / DM changed
        if not (kl.DEAD_LO <= a < KEEP_104):
            assert pm.get(a) == pm2.get(a), f"PM {a:#x} changed"
    for a in set(dm) | set(dm2):
        if not (LO_REC <= a < LO_REC + 8):
            assert dm.get(a) == dm2.get(a), f"DM {a:#x} changed"
    return new, syms, row, len(s.words), len(e2), len(new)


f2b = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
b2f = lambda b: struct.unpack('<f', struct.pack('<I', b))[0]
f32 = lambda x: b2f(f2b(x))


def _sim(pm, mem):
    s = ssim.Sim()
    s.pm.update(pm)
    s.dm.update(mem)
    for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)):
        s.set(0x20 + k, v)
    for k in (1, 2, 3, 12):
        s.set(0x30 + k, 7)                                       # dirty L1, L2, L3, L12
    s.set(0x16, 0x9000)
    s.set(0x17, 0x9000)
    return s


def simulate(e2_new, syms, row):
    """ListenOut on the built Entry 2: each output read with every Listen Output value, flags on all / part / no
    samples; the phones' read and its hand-over of DSP0's feed; two blocks in a row with ListenWrite; the control
    and init functions up to their jump to the stock ones. L1..L12 dirty on entry (the executor never resets them)."""
    w = list(struct.unpack('<%dI' % (len(e2_new) // 4), e2_new))
    pm, dm = view(w)
    assert [dm[LO_REC + k] for k in range(8)] == row
    lo, li, lc, lw = row[5], row[1], row[4], dm[kl.LW_REC + 5]
    SB, W = kl.SBUS, kl.SBUS_W
    bus = lambda n: SB + W * n
    lb = bus(LBUS)
    state, out, feed, key = 0x10000, 0x10200, 0x10e00, 0x10100
    allowed_common = {0xe3d33}
    rd = lambda m, a, n=16: [b2f(m.get(a + k, 0)) for k in range(n)]
    n_ins = set()

    def run_lo(mem, b, mode, with_feed):
        mem = dict(mem)
        mem[state], mem[state + 1] = b, mode
        s = _sim(pm, mem)
        s.set(0x40, state)
        s.set(0x41, feed if with_feed else 0x10f00)
        s.set(0x42, out)
        ws, wr0 = [], s.wr
        s.wr = lambda a, v: (ws.append(a & 0xffffffff), wr0(a, v))[1]
        n = s.call(lo, limit=10000)
        n_ins.add(n)
        return s.dm, set(ws)

    base = dict(dm)
    for k in range(W * kl.SBUS_N):
        base[k + SB] = 0
    keyv = [((k * 7) % 19 - 9) / 11.0 for k in range(16)]
    mix = [((k * 13) % 17 - 8) / 9.0 for k in range(32)]
    dsp0 = [((k * 5) % 11 - 5) / 7.0 for k in range(16)]
    flags = {"none": [0.0] * 16, "all": [1.0] * 16, "part": [1.0 if 4 <= k < 10 else 0.0 for k in range(16)],
             "two": [2.0] * 16, "half": [0.5 if k % 2 else 0.49 for k in range(16)]}
    modes = [0, 1, 2, 3, 4, 5, 6, 10, 0xffffffff, f2b(2.0)]
    cases = 0
    # the output reads (no feed input)
    for b in (2, 3, 4, 5):          # only these four (and 238, the phones) run ListenOut: verify_b0
        for mode in modes:
            for fname, fl in flags.items():
                mem = dict(base)
                for k, x in enumerate(mix):
                    mem[bus(b) + k] = f2b(x)
                for k in range(16):
                    mem[lb + k], mem[lb + 16 + k] = f2b(keyv[k]), f2b(fl[k])
                lb_before = rd(mem, lb, 32)
                mix_r = rd(mem, bus(b), 32)
                m2, ws = run_lo(mem, b, mode, False)
                got = rd(m2, out, 32)
                sel = b in BUS_OUT and mode == BUS_OUT[b]
                want = [(f32(keyv[k % 16]) if sel and fl[k % 16] >= 0.5 else mix_r[k]) for k in range(32)]
                assert got == want, f"bus {b} mode {mode:#x} flags {fname}\n{got}\n{want}"
                assert rd(m2, bus(b), 32) == [0.0] * 32, f"bus {b}: not zeroed"
                assert rd(m2, lb, 32) == lb_before, f"bus {b}: bus 11 changed"
                assert ws <= set(range(bus(b), bus(b) + 32)) | set(range(out, out + 32)) | allowed_common, \
                    f"bus {b} mode {mode}: wrote elsewhere"
                cases += 1
    # the phones: replacement from bus 11, then bus 11 = the feed
    for mode in modes:
        for fname, fl in flags.items():
            for ffl in ("none", "all", "part"):
                mem = dict(base)
                for k, x in enumerate(mix):
                    mem[bus(PHONES_BUS) + k] = f2b(x)
                for k in range(16):
                    mem[lb + k], mem[lb + 16 + k] = f2b(keyv[k]), f2b(fl[k])
                    mem[feed + k], mem[feed + 16 + k] = f2b(dsp0[k]), f2b(flags[ffl][k])
                mix_r = rd(mem, bus(PHONES_BUS), 32)
                feed_before = rd(mem, feed, 32)
                m2, ws = run_lo(mem, PHONES_BUS, mode, True)
                got = rd(m2, out, 32)
                want = [(f32(keyv[k % 16]) if fl[k % 16] >= 0.5 else mix_r[k]) for k in range(32)]
                assert got == want, f"phones mode {mode} flags {fname}"
                assert rd(m2, bus(PHONES_BUS), 32) == [0.0] * 32
                assert rd(m2, lb, 32) == feed_before and rd(m2, feed, 32) == feed_before, "phones: bus 11 hand-over"
                assert ws <= set(range(bus(PHONES_BUS), bus(PHONES_BUS) + 32)) | set(range(lb, lb + 32)) | \
                    set(range(out, out + 32)) | allowed_common, "phones: wrote elsewhere"
                cases += 1
    # two blocks: DSP0's feed F1 (block 1) + a DSP1 gate's key G (block 2) reach 1/4" (mode 2) and the phones
    mem = dict(base)
    for k in range(16):
        mem[feed + k], mem[feed + 16 + k] = f2b(dsp0[k]), f2b(1.0)
    mem, _ = run_lo(mem, PHONES_BUS, 2, True)                    # block 1: no listen on DSP1 yet
    for k in range(16):
        mem[feed + k], mem[feed + 16 + k] = 0, 0                 # block 2: DSP0 stopped
        mem[key + k] = f2b(keyv[k])
    s = _sim(pm, mem)
    s.set(0x40, state); s.set(0x41, key); s.set(0x42, 0x10f00)
    s.call(lw, limit=10000)                                      # block 2: a DSP1 gate listening
    mem = s.dm
    both = [f32(f32(dsp0[k]) + f32(keyv[k])) for k in range(16)]
    for k, x in enumerate(mix):
        mem[bus(2) + k] = f2b(x)
    m2, _ = run_lo(mem, 2, 2, False)
    assert rd(m2, out, 32) == both + both, "two blocks: 1/4\""
    for k, x in enumerate(mix):
        m2[bus(PHONES_BUS) + k] = f2b(x)
    m3, _ = run_lo(m2, PHONES_BUS, 2, True)
    assert rd(m3, out, 32) == both + both, "two blocks: phones"
    assert rd(m3, lb, 32) == [0.0] * 32, "two blocks: bus 11 = the (silent) feed"
    cases += 1
    # control: pid 2 -> state word 1 (int or float made int), then the stock control with R4 / R8 / R12 as given
    data = 0x10300
    for pid, val, want in ((2, 3, 3), (2, f2b(4.0), 4), (2, f2b(1.0), 1), (2, 0, 0), (1, 7, None), (3, 9, None)):
        mem = dict(base)
        mem[0x10400] = data                                      # the state: word 0 -> its words
        mem[data], mem[data + 1] = 0x55, 0x66
        mem[0x10500] = val
        hit = []
        s = _sim(pm, mem)
        s.hle[STOCK_CTRL] = lambda sim: (hit.append((sim.R(4), sim.R(8), sim.R(12))), False)[1]
        s.setR(4, pid); s.setR(8, 0x10500); s.setR(12, 0x10400)
        ws, wr0 = [], s.wr
        s.wr = lambda a, v: (ws.append(a & 0xffffffff), wr0(a, v))[1]
        s.call(lc, limit=200)
        assert hit == [(pid, 0x10500, 0x10400)], hit
        assert s.dm[data] == 0x55 and s.dm[data + 1] == (0x66 if want is None else want), (pid, val, s.dm[data + 1])
        assert set(ws) <= ({data + 1} if want is not None else set()), ws
        cases += 1
    # init: state word 1 = 0, then the stock init with R4 as given
    mem = dict(base)
    mem[0x10400] = data
    mem[data], mem[data + 1] = 0x55, 0x66
    hit = []
    s = _sim(pm, mem)
    s.hle[STOCK_INIT] = lambda sim: (hit.append(sim.R(4)), False)[1]
    s.setR(4, 0x10400)
    s.call(li, limit=200)
    assert hit == [0x10400] and s.dm[data] == 0x55 and s.dm[data + 1] == 0
    cases += 1
    return cases, max(n_ins)


# ---------------------------------------------------------------- Entry 5, Blob 0
def apply_b0(b0):
    nb = list(b0)
    d1 = table(b0, DSP1)
    assert len(d1) == D1_N, f"DSP1 has {len(d1)} members"
    _, h1 = header(b0, DSP1)
    at = lambda k, f: h1[3] + 20 * k + f
    io = lambda r, k: [b0[r[k + 1] + j] for j in range(r[k])]
    for m, b in SW.items():
        r = d1[m]
        assert r[6] == kl.ST_READ and init_list(b0, r) == [1, b] and r[13:16] == [1, 0, 0] and io(r, 7) == [], \
            f"DSP1 member {m} is not the stock read of bus {b}"
        nb[at(m, 6)], nb[at(m, 13)] = LO_ID, DM_NEW
    r = d1[D1_RD]
    assert r[6] == LO_ID and init_list(b0, r) == [1, PHONES_BUS] and r[13:16] == [1, 0, 0], "238 is not ListenRead"
    nb[at(D1_RD, 13)] = DM_NEW
    return nb


def verify_b0(b0, nb):
    pa.sharc_blob0_check(nb, max_words=BLOB0_CAP)
    heap = [max(sums(b0, gr)[i] for gr in GRAPHS) for i in (0, 1)]
    assert all(max(sums(nb, gr)[i] for gr in GRAPHS) <= heap[i] for i in (0, 1)), "the heaps would have to grow"
    assert sums(nb, DSP0) == sums(b0, DSP0)
    so, sn = sums(b0, DSP1), sums(nb, DSP1)
    assert sn == [so[0] + len(SW) + 1, so[1], so[2]], (so, sn)
    diff = [k for k in range(len(b0)) if b0[k] != nb[k]]
    _, h1 = header(b0, DSP1)
    want = sorted([h1[3] + 20 * m + 6 for m in SW] + [h1[3] + 20 * m + 13 for m in list(SW) + [D1_RD]])
    assert diff == want, "Blob 0 changed elsewhere"
    d1n = table(nb, DSP1)
    assert len(d1n) == D1_N and header(nb, DSP1)[1] == header(b0, DSP1)[1]
    io = lambda r, k: [nb[r[k + 1] + j] for j in range(r[k])]
    for c in range(0x600000, 0x600000 + nb[0xf]):             # 0x105 only at the five; bus 11 read only by them
        try:
            tt = table(nb, c)
        except Exception:
            continue
        for k, r in enumerate(tt):
            if r[4] == 0 and r[6] == LO_ID:
                assert c == DSP1 and k in list(SW) + [D1_RD], f"{c:#x} member {k} uses {LO_ID:#x}"
            if r[4] == 0 and r[6] in (kl.ST_READ, kl.ST_WRITE) and init_list(nb, r)[1:] == [LBUS]:
                assert (c, k, r[6]) == (DSP0, kl.D0_RD, kl.ST_READ), f"{c:#x} member {k} uses bus {LBUS}"
    for m, b in SW.items():
        r = d1n[m]
        assert r[6] == LO_ID and init_list(nb, r) == [1, b] and r[13] == DM_NEW and io(r, 7) == []
    assert d1n[D1_RD][6] == LO_ID and io(d1n[D1_RD], 7) == list(kl.D1_FEED)


# ---------------------------------------------------------------- blob 2 (HD2_AppDSP1)
def apply_blob2(words):
    x = mb.Blob.load(words)
    assert mb.semantic(mb.Blob.load(x.dump())) == mb.semantic(x), "blob 2 does not survive a re-layout"
    pm = x.pm
    nodes, edges = pmenu.tables(pm)
    a, d, e = pm[0], pm[6], pm[8]
    nA, nC, nD, nE = pm[18], pm[20], pm[21], pm[22]
    ct = [list(pm[pm[4] + 4 * k: pm[4] + 4 * k + 4]) for k in range(nC)]
    dt = [list(pm[d + 4 * k: d + 4 * k + 4]) for k in range(nD)]
    et = [list(pm[e + 4 * k: e + 4 * k + 4]) for k in range(nE)]
    nodes = [list(pm[a + 10 * k: a + 10 * k + 10]) for k in range(nA)]
    assert SLOT not in [r[2] for r in dt], f"slot {SLOT} is taken"
    (tin,) = [r[0] for r in dt if r[2] == TMPL_IN_SLOT]
    assert nodes[tin][3] == INT_INPUT_OP, "phonesSelect's input is not an int input"
    tw = [k for k, nd in enumerate(nodes) if nd[3] == WRITE_OP and nd[0] in x.map_refs and pm[nd[0] + 2] == 1
          and len(x.value(pm[nd[0]])) == 1 and x.value(pm[nd[0]])[0] != 0]
    assert tw, "no member-parameter writer"
    tmpl_w = nodes[tw[0]]
    assert all(nodes[k][3:] == tmpl_w[3:] for k in tw), "member writers differ in shape"
    old_mt = pm[pm[10]: pm[10] + 8 * pm[23]]
    for k in x.map_refs:
        assert not (pm[10] <= k < pm[10] + 8 * pm[23]), "a ref inside the member table"
    # the phones menu appended the node and edge tables at the map's end: drop them (rewritten below), so the
    # map grows by what it gains, not by another copy
    assert pm[0] + 10 * nA == pm[4] and pm[4] + 4 * nC == len(pm), "the node / edge tables are not the map's end"
    assert all(not (k >= pm[0]) for k in x.map_refs) and all(nd[0] < pm[0] for nd in nodes), "data after the tables"
    assert all(t < pm[0] for t in (pm[2], pm[6], pm[8], pm[10])), "another table after the nodes"
    del pm[pm[0]:]
    i = len(nodes)
    nodes.append([nodes[tin][0], 0, i] + list(nodes[tin][3:]))
    dt.append([i, len(et), SLOT, 0])
    et.append([i, len(et), len(et), 0])
    ws = {}
    for m in SW:
        data = len(pm)
        pm += [x.array([m + 1]), PID, 1]                       # {path: member m, pid 2, a member parameter}
        x.map_refs.append(data)
        x.reloc_order.append(("m", data))
        wi = len(nodes)
        nodes.append([data, 0, wi] + list(tmpl_w[3:]))
        ct.append([i, wi, 0, 0])
        ws[m] = wi
    ct.sort(key=lambda r: r[0])                                # stock order: by source node (stable)
    pm[0] = len(pm)
    pm += [w for nd in nodes for w in nd]
    pm[4] = len(pm)
    pm += [w for r in ct for w in r]
    pm[6] = len(pm)
    pm += [w for r in dt for w in r]
    pm[8] = len(pm)
    pm += [w for r in et for w in r]
    pm[10] = len(pm)
    pm += old_mt                                               # the member table moves, as is, after E
    pm[18], pm[20], pm[21], pm[22] = len(nodes), len(ct), len(dt), len(et)
    pm[12:18] = pmenu.pmap_sizes(pm)
    root = x.array([0])
    x.reloc_order.append(("p", len(x.pins)))
    x.pins.append([root, SLOT, x.value_array([DEFAULT]), 1])
    for m in SW:
        x.reloc_order.append(("p", len(x.pins)))
        x.pins.append([x.array([m + 1]), PID, x.value_array([DEFAULT]), 1])
    return x.dump(), i, ws


def evaluate(words, value):
    """{member: the value its pid 2 writer gets} for slot SLOT = value (int input -> write, op 1 passes it on)."""
    x = mb.Blob.load(words)
    pm = x.pm
    nodes, edges = pmenu.tables(pm)
    dts = [pm[pm[6] + 4 * k: pm[6] + 4 * k + 4] for k in range(pm[21])]
    (inp,) = [r[0] for r in dts if r[2] == SLOT]
    assert nodes[inp][3] == INT_INPUT_OP
    out = {}
    for f, t, _, k in edges:
        if f == inp:
            nd = nodes[t]
            assert nd[3] == WRITE_OP and k == 0 and [ff for ff, tt, _, _ in edges if tt == t] == [inp]
            path, pid, kind = x.value(pm[nd[0]]), pm[nd[0] + 1], pm[nd[0] + 2]
            assert len(path) == 1 and pid == PID and kind == 1
            out[path[0] - 1] = value
    return out


def verify_blob2(old_words, new_words, i_in, ws):
    old, new = mb.Blob.load(old_words), mb.Blob.load(new_words)
    assert new.dump() == new_words, "the new blob 2 does not round-trip"
    assert not mb.stock_rules(new), f"blob 2 breaks the stock array rules: {mb.stock_rules(new)}"
    so, sn = mb.semantic(old), mb.semantic(new)
    assert sn[0:3] == so[0:3] and sn[7] == so[7], "header, tree or sub list changed"
    want_pins = [((0,), SLOT, (DEFAULT,), 1)] + [((m + 1,), PID, (DEFAULT,), 1) for m in SW]
    assert sn[5][:len(so[5])] == so[5] and sn[5][len(so[5]):] == want_pins, "init records"
    po, pn = old.pm, new.pm
    n_o, e_o = pmenu.tables(po)
    n_n, e_n = pmenu.tables(pn)
    assert len(n_n) == len(n_o) + 1 + len(SW)
    dat = lambda x, nd: [("ref", tuple(x.value(x.pm[nd[0]])))] + x.pm[nd[0] + 1: nd[0] + 3] \
        if nd[0] in x.map_refs else x.pm[nd[0]: nd[0] + 4]
    assert [dat(old, nd) for nd in n_o] == [dat(new, nd) for nd in n_n[:len(n_o)]], "old nodes' data"
    assert [nd[1:] for nd in n_o] == [nd[1:] for nd in n_n[:len(n_o)]], "old nodes"
    assert sorted(map(tuple, e_n)) == sorted(map(tuple, e_o + [[i_in, w, 0, 0] for w in ws.values()])), "edges"
    dto = [po[po[6] + 4 * k: po[6] + 4 * k + 4] for k in range(po[21])]
    dtn = [pn[pn[6] + 4 * k: pn[6] + 4 * k + 4] for k in range(pn[21])]
    assert dtn[:len(dto)] == dto and dtn[-1][0] == i_in and dtn[-1][2] == SLOT
    assert pn[23] == po[23] and pn[pn[10]: pn[10] + 8 * pn[23]] == po[po[10]: po[10] + 8 * po[23]], "member table"
    assert pn[10] == pn[8] + 4 * pn[22] and len(pn) == pn[10] + 8 * pn[23], "member table not at the map's end"
    for v in range(0, 6):
        assert evaluate(new_words, v) == {m: v for m in SW}, f"value {v}"


# ---------------------------------------------------------------- Entry 4
def apply_e4(e4):
    e = bytearray(e4)
    h = list(struct.unpack_from('<10I', e, 0))
    db = pa.parse_entry3_full(bytes(e))
    m = pa.find_model(db, APP)
    w = list(m['words'])
    n = w[6]
    assert w[6] == w[7] == len(m['params']) == 57, f"{APP} has {len(m['params'])} parameters"
    assert SLOT not in [p['slot'] for p in m['params']]
    idx = {}
    for k, s in enumerate(db['strings']):
        idx.setdefault(s, k)
    assert NAME not in idx and STATE not in idx, "the strings exist already"
    so = h[3]
    nstr, slen = struct.unpack_from('<2I', e, so)
    assert nstr == len(db['strings'])
    recs = bytes(e[so + 8: so + 8 + 12 * nstr])
    data = bytes(e[so + 8 + 12 * nstr: so + slen])
    assert slen == h[5] and zlib.crc32(bytes(e[so: so + slen])) & 0xffffffff == h[4], "string section header"
    for s in (NAME, STATE):
        raw = s.encode('latin1')
        recs += struct.pack('<3I', len(data), zlib.crc32(raw) & 0xffffffff, len(raw))
        data += raw + b'\x00'
        idx[s] = nstr
        nstr += 1
    section = struct.pack('<2I', nstr, 8 + len(recs) + len(data)) + recs + data
    nxt = min(x for x in (h[6], h[8]) + tuple(mm['words'][k] for mm in db['models'] for k in (1, 10, 11)) if x > so)
    assert so + len(section) <= nxt, f"the strings do not fit before the next table ({so + len(section):#x} > {nxt:#x})"
    e[so: so + len(section)] = section
    h[5] = len(section)
    h[4] = zlib.crc32(section) & 0xffffffff
    base = (len(e) + 3) & ~3
    e += bytes(base - len(e))
    st = [struct.unpack_from('<5I', e, w[10] + 20 * k) for k in range(n)]
    ps = [struct.unpack_from('<5I3i', e, w[11] + 32 * k) for k in range(n)]
    assert [s[4] for s in st] == list(range(n))
    tmpl_s = [s for s, p in zip(st, ps) if p[4] == TMPL_IN_SLOT][0]          # phonesSelect's: an int
    tmpl_p = [p for p in ps if p[4] == TMPL_IN_SLOT][0]
    no_meta = [p for p in ps if p[0] == 0][0][1]                # the shared empty meta pointer
    assert tmpl_s[3] == TYPE_INT and tmpl_p[3] == TYPE_INT
    tail = bytearray()
    w[10] = base
    tail += bytes(e[m['words'][10]: m['words'][10] + 20 * n]) + struct.pack('<5I', tmpl_s[0], tmpl_s[1], idx[STATE],
                                                                           TYPE_INT, n)
    w[11] = base + len(tail)
    tail += bytes(e[m['words'][11]: m['words'][11] + 32 * n]) + \
        struct.pack('<5I3i', 0, no_meta, idx[NAME], TYPE_INT, SLOT, MIN, MAX, DEFAULT)
    w[6], w[7] = n + 1, n + 1
    e += tail
    struct.pack_into('<14I', e, m['off'], *w)
    h[2] = len(e)
    struct.pack_into('<10I', e, 0, *h)
    return bytes(e), idx[NAME]


def verify_e4(old, new, name_idx):
    a, b = pa.parse_entry3_full(old), pa.parse_entry3_full(new)
    assert len(a['models']) == len(b['models'])
    for ma, mbm in zip(a['models'], b['models']):
        if ma['name'] != APP:
            assert repr(ma['params']) == repr(mbm['params']) and ma['meta'] == mbm['meta'], ma['name']
            continue
        nooff = lambda ps: repr([{k: v for k, v in p.items() if k != 'off'} for p in ps])
        assert nooff(mbm['params'][:-1]) == nooff(ma['params'])
        p = mbm['params'][-1]
        assert p['name'] == NAME and p['slot'] == SLOT and p['type'] == TYPE_INT and p['meta'] == {}
        raw = struct.unpack_from('<5I3i', new, p['off'])
        assert raw[2] == name_idx and raw[5:] == (MIN, MAX, DEFAULT), raw
    assert b['strings'][:len(a['strings'])] == a['strings'] and b['strings'][name_idx] == NAME
    assert b['strings'][len(a['strings']):] == [NAME, STATE]


# ---------------------------------------------------------------- Entry 0: hook R's string index
def apply_e0(e0, name_idx):
    im = smain.Image(e0)
    cave_r = im.u32(lr.LIT) & ~1
    o = lr.offsets()
    va = cave_r - o["R"]
    cave_k = im.u32(va + o["cave_k"]) & ~1
    lr.verify(im, va, o["R"], cave_k)                          # hook R with the placeholder, as stage_main built it
    magic = struct.pack("<I", lr.STRID_MAGIC)
    assert bytes(im.b).count(magic) == 1, "the placeholder is not unique"
    im.wr(va + o["strid"], struct.pack("<I", name_idx))
    lr.verify(im, va, o["R"], cave_k, name_idx)
    new = bytes(im.b)
    diff = [i for i in range(len(e0)) if e0[i] != new[i]]
    assert 1 <= len(diff) <= 4 and diff[-1] - diff[0] < 4, f"Entry 0 changed at {len(diff)} bytes"
    return new, va + o["strid"]


# ---------------------------------------------------------------- the stage
def main():
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")]
    part = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--part=")), "all")
    assert part in ("all", "db", "dsp", "dsp238", "dspout", "dmonly", "codeonly"), part
    dsp, db = part in ("all", "dsp", "dsp238", "dspout", "dmonly", "codeonly"), part in ("all", "db")
    data, _ = pa.load_l6ia_from_any(src)
    ents = l6ia.parse(data)
    e2 = data[ents[E_DSP]['payload_off']: ents[E_DSP]['payload_off'] + ents[E_DSP]['payload_len']]
    new2, syms, row, n_code, n_old2, n_new2 = apply_e2(e2)
    n_cases, n_ins = simulate(new2, syms, row)
    if not dsp:
        new2 = e2
    if part == "dspout":                                       # our init / control unused: the stock read's
        w2 = list(struct.unpack('<%dI' % (len(new2) // 4), new2))
        old_blk = pa.pack_init_l32(LO_REC, row)
        row = [LO_ID, STOCK_INIT, 0, 0, STOCK_CTRL, syms["LO"], DM_NEW, 0]
        hit = [i for i in range(len(w2) - len(old_blk) + 1) if w2[i: i + len(old_blk)] == old_blk]
        assert len(hit) == 1, hit
        w2[hit[0]: hit[0] + len(old_blk)] = pa.pack_init_l32(LO_REC, row)
        new2 = struct.pack('<%dI' % len(w2), *w2)
        assert [view(w2)[1][LO_REC + k] for k in range(8)] == row
    if part == "codeonly":                                     # ListenOut's code at 238 alone: stock init / control, 1 DM word
        w2 = list(struct.unpack('<%dI' % (len(new2) // 4), new2))
        old_blk = pa.pack_init_l32(LO_REC, row)
        row = [LO_ID, STOCK_INIT, 0, 0, STOCK_CTRL, syms["LO"], 1, 0]
        hit = [i for i in range(len(w2) - len(old_blk) + 1) if w2[i: i + len(old_blk)] == old_blk]
        assert len(hit) == 1, hit
        w2[hit[0]: hit[0] + len(old_blk)] = pa.pack_init_l32(LO_REC, row)
        new2 = struct.pack('<%dI' % len(w2), *w2)
        assert [view(w2)[1][LO_REC + k] for k in range(8)] == row
    if part == "dmonly":                                       # GK31's code and row, only the row's DM words 1 -> 2
        w2 = list(struct.unpack('<%dI' % (len(e2) // 4), e2))
        old_blk = pa.pack_init_l32(LO_REC, OLD_ROW)
        row = OLD_ROW[:6] + [DM_NEW, 0]
        hit = [i for i in range(len(w2) - len(old_blk) + 1) if w2[i: i + len(old_blk)] == old_blk]
        assert len(hit) == 1, hit
        w2[hit[0]: hit[0] + len(old_blk)] = pa.pack_init_l32(LO_REC, row)
        new2 = struct.pack('<%dI' % len(w2), *w2)
        pm_a, dm_a = view(list(struct.unpack('<%dI' % (len(e2) // 4), e2)))
        pm_b, dm_b = view(w2)
        assert pm_a == pm_b and [a for a in set(dm_a) | set(dm_b) if dm_a.get(a) != dm_b.get(a)] == [LO_REC + 6]
    e4 = pa.get_entry_swapped(data, E_DB)
    e5 = pa.get_entry_swapped(data, E_GL)
    e0 = pa.get_entry_swapped(data, E_MAIN)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    l0, o0 = t2.directory(w)[0]
    b0 = w[o0: o0 + l0]
    nb0 = apply_b0(b0)
    verify_b0(b0, nb0)
    if not dsp:
        nb0 = b0
    if part == "codeonly":
        nb0 = b0
    if part in ("dsp238", "dmonly"):                           # only 238's DM words; the four outputs stock
        _, h1 = header(b0, DSP1)
        nb0 = list(b0)
        nb0[h1[3] + 20 * D1_RD + 13] = DM_NEW
        assert [k for k in range(len(b0)) if b0[k] != nb0[k]] == [h1[3] + 20 * D1_RD + 13]
        pa.sharc_blob0_check(nb0, max_words=BLOB0_CAP)
    out = pmenu.replace_blob(w, 0, nb0)
    k = t2.BLOB_DSP1
    assert pa.find_model(pa.parse_entry3_full(e4), APP)['blob_index'] == k
    lk, ok = t2.directory(out)[k]
    blob = out[ok: ok + lk]
    nblob, i_in, ws = apply_blob2(blob)
    verify_blob2(blob, nblob, i_in, ws)
    if not db:
        nblob = blob
    out = pmenu.replace_blob(out, k, nblob)
    for j, (ln, off) in enumerate(t2.directory(w)):
        lj, oj = t2.directory(out)[j]
        if j == 0:
            assert out[oj: oj + lj] == nb0
        elif j == k:
            assert out[oj: oj + lj] == nblob
        else:
            assert lj == ln and out[oj: oj + lj] == w[off: off + ln], f"blob {j} changed"
    new5 = struct.pack('<%dI' % len(out), *out)
    new4, name_idx = apply_e4(e4)
    verify_e4(e4, new4, name_idx)
    if not db:
        new4 = e4
    if part == "all":
        new0, strid_va = apply_e0(e0, name_idx)
    else:                                                      # no hook R in these builds
        assert struct.pack("<I", lr.STRID_MAGIC) not in e0, "hook R is in a bisect build"
        new0 = e0
    img, _, _ = l6ia.rebuild_archive(data, {E_DSP: l6ia.swap32(new2), E_GL: new5, E_DB: new4, E_MAIN: new0})
    e = l6ia.parse(img)[E_DSP]
    assert img[e['payload_off']: e['payload_off'] + e['payload_len']] == new2
    assert pa.get_entry_swapped(img, E_GL) == new5 and pa.get_entry_swapped(img, E_DB) == new4
    im = smain.Image(pa.get_entry_swapped(img, E_MAIN))         # (repacking refreshes Entry 0's internal CRCs)
    if part == "all":
        o = lr.offsets()
        va = strid_va - o["strid"]
        lr.verify(im, va, o["R"], im.u32(va + o["cave_k"]) & ~1, name_idx)
    e0n = pa.get_entry_swapped(img, E_MAIN)
    assert len(e0n) == len(e0) and sum(x != y for x, y in zip(e0n, e0)) <= 4 + 16, "Entry 0 changed elsewhere"
    assert pa.get_entry_swapped(img, E_COPY) == pa.get_entry_swapped(data, E_COPY), "Entry 1 changed"
    for j in range(3, 16):
        if j in (E_DB, E_GL):
            continue
        try:
            assert pa.get_entry_swapped(img, j) == pa.get_entry_swapped(data, j), f"Entry {j} changed"
        except IndexError:
            break
    for j, keep in ((E_DSP, dsp), (E_GL, (dsp or db) and part != "codeonly"), (E_DB, db)):
        same = pa.get_entry_swapped(img, j) == pa.get_entry_swapped(data, j)
        assert same != keep, f"Entry {j}: {'changed' if not keep else 'unchanged'} in part {part}"
    open(dst, "wb").write(img)
    print(f"listen-route: part {part}: " + {"all": "everything", "db": "the model database only (Entry 4 + blob 2)",
                                             "dsp": "the DSP only (Entry 2 + Blob 0)",
                                             "dsp238": "Entry 2 as dsp, Blob 0: 238's DM words only",
                                             "dmonly": "GK31's code; row 0x105 and member 238: 2 DM words",
                                             "codeonly": "ListenOut's code at 238 (stock init / control, 1 DM word); Blob 0 stock",
                                             "dspout": "Entry 2 with the stock init / control in row 0x105, Blob 0 as dsp"}[part])
    print(f"listen-route: ListenOut {LO_ID:#x} @ {syms['LO']:#x} (control {syms['LC']:#x}, init {syms['LI']:#x}), "
          f"ListenWrite unchanged @ {syms['LW']:#x}: {n_code} instructions of {KEEP_104 - kl.DEAD_LO} (0x104 kept); row {LO_REC:#x} "
          f"{DM_NEW} DM words")
    print(f"listen-route: simulator on the built Entry 2 PASS ({n_cases} cases: every output read x Listen Output value "
          f"x flags, the phones' hand-over, two blocks with ListenWrite, control, init; at most {n_ins} instructions)")
    print(f"listen-route: DSP1 members {', '.join(map(str, SW))} stock read -> ListenOut, +{len(SW) + 1} DM words "
          f"(238 too); still {D1_N} members")
    print(f"listen-route: {APP} blob {k} {lk} -> {len(nblob)} words, slot {SLOT} input node {i_in} -> pid {PID} of "
          f"{', '.join(f'{m} (node {n})' for m, n in ws.items())}; Entry 4 {NAME} (string {name_idx}) int "
          f"{MIN}..{MAX} default {DEFAULT}" + (f"; hook R string index at {strid_va:#x}" if part == "all" else ""))
    print(f"Entry 2: {n_old2:#x} -> {n_new2:#x} bytes ({E2_MAX - n_new2} spare)")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
