#!/usr/bin/env python3
"""Listen test 1 (docs/KEY_LISTEN_TEST13.md, plan docs/KEY_LISTEN_PLAN.md): Key Listen on Hard Gate Mono,
headphones only ("Phones Only"), no Global Setting.

Runs after stage_gate_keyfilt.py (build 11). The listen feed is stereo bus 11 (free on both DSPs):
left = the key (summed over listening gates), right = the "listening" flag (1.0 per listening gate).

Entry 2 (DSP code), two new primitives in the place of three stock ones no graph uses (0x20f, 0x105, 0x104:
ISA 0x8ea06..0x8ea66, self-contained, no branch from anywhere lands inside; their stock bytes are checked):
  ListenWrite 0x20f  adds the key buffer into bus 11 left and 1.0 into bus 11 right
  ListenRead  0x105  the stock stereo read of its bus (the headphone bus 10), then: where bus 11's flag is
                     >= 0.5, both channels = bus 11's key; bus 11 zeroed (its only reader on DSP1)
  registry rows 0x200590 / 0x200598 take the stock stereo write / read rows' functions (state = bus number)
Entry 5, Blob 0:
  Hard Gate Mono  member 7 = ListenWrite of buffer 1 (the key after Low / High Cut), enabled by root port 1
                  (new); the output member moves 7 -> 8
  DSP0            member 85 (stereo read -> link channels 2/3, received nowhere): bus 1 -> bus 11
  DSP1            member 238 (the headphone bus 10 read): stock stereo read -> ListenRead
                  appended 245..247: receive link channels 2, 3 -> stereo write bus 11 (DM +3)
Entry 5, the gate's model blob: an int input for slot 9 (Key Listen) writing root port 1; defaults 0.
Entry 4: the parameter KeyListen (slot 9, list Off / On, shown "Key Listen" / "Listen", default Off).
Entry 0: the gate's Table 2 counts 8 -> 9; its Table 1 DSP cost 170 -> 180.

usage: stage_key_listen.py <in.l6ia> <out.l6ia>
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
from stage_model import BLOB0_CAP  # noqa: E402
from stage_slots import sums, GRAPHS  # noqa: E402
from stage_gate_key2 import table, header, init_list, evaluate_key, GATE, DSP0, DSP1, CORE, LINK_SEND, LINK_RECV  # noqa: E402
from stage_bus_peek import PEEK, view, blocks, kernel_free  # noqa: E402
from stage_kernel import E2_MAX  # noqa: E402
from stage_gate_keyfilt import member_table, BIQUAD, N_PAR as KF_N_PAR, COST_NEW as KF_COST  # noqa: E402

E_MAIN, E_COPY, E_DSP, E_DB, E_GL = 0, 1, 2, 4, 5
MODEL = "HD2_GateHardGateMono"
# ---- Entry 2
REG = 0x200000
LW_ID, LR_ID = 0x20f, 0x105
LW_REC, LR_REC = 0x200590, 0x200598
DEAD_LO, DEAD_HI, DEAD_CRC = 0x8ea06, 0x8ea66, 0x6fb593f1          # 0x20f, 0x105, 0x104's code, stock
STOCK_RECS = {LW_REC: [0x20f, 0x61636e, 0x0, 0x0, 0x616253, 0x8ea06, 0x9, 0x6],
              LR_REC: [0x105, 0x616497, 0x0, 0x0, 0x6163cc, 0x8ea2d, 0x4, 0x3],
              0x2005a0: None,                                         # 0x104 (checked unused, row left as is)
              0x200318: [0x261a, 0x610f68, 0x0, 0x0, 0x610f4f, 0x8d953, 0x1, 0x0],   # stereo read
              0x2003e0: [0x25e8, 0x611b94, 0x0, 0x0, 0x611b7b, 0x8dc37, 0x1, 0x0]}   # stereo write
S_READ, S_WRITE = 0x8d953, 0x8dc37
S_CRC = {S_READ: 0x9a01565d, S_WRITE: 0xdbc714b9}                    # 24 instructions each, stock
ST_READ, ST_WRITE = 0x261a, 0x25e8
SBUS, SBUS_N, SBUS_W = 0xe70d2, 12, 32                               # stereo buses: base, count, words each
LBUS, HBUS = 11, 10                                                  # the listen bus, the headphone bus
LBUS_A = SBUS + SBUS_W * LBUS
SRC = f"""
.section pm {DEAD_LO:#x}
LW:     B12 = {LBUS_A:#x};     // ListenWrite: bus 11 left += key, right += 1.0 (I1 = the key buffer)
        L12 = 0;
        M12 = 1;
        L1 = 0;
        M1 = 1;
        R2 = 1.0;
        LCNTR = 16, DO lw1 UNTIL LCE;
        R0 = DM(I1, M1);
        R1 = PM(0, I12);
        F1 = F0 + F1;
lw1:    PM(I12, M12) = R1;
        LCNTR = 16, DO lw2 UNTIL LCE;
        R1 = PM(0, I12);
        F1 = F1 + F2;
lw2:    PM(I12, M12) = R1;
        RTS (LR);
LR:     CALL {S_READ:#x};      // ListenRead: the stock read of bus 10 -> I2 (32 words: left 16, right 16)
        I2 = B2;
        L2 = 0;
        M2 = 1;
        B3 = B2;
        L3 = 0;
        M3 = 1;
        B12 = {LBUS_A:#x};
        L12 = 0;
        M12 = 1;
        L1 = 0;                 // I1 = DSP0's feed from the links (key 16, flag 16)
        M1 = 1;
        MODIFY(I3, 16);         // I3 = the right half
        R2 = 0;
        R15 = 0.5;
        LCNTR = 16, DO lr1 UNTIL LCE;
        R0 = PM(0, I12);        // key: bus 11 (this DSP's gates) + DSP0's
        R5 = DM(0, I1);
        F0 = F0 + F5;
        R1 = PM(16, I12);       // flag: the same
        R5 = DM(16, I1);
        F1 = F1 + F5;
        MODIFY(I1, M1);
        PM(16, I12) = R2;       // bus 11 zeroed as it is read
        PM(I12, M12) = R2;
        R3 = DM(0, I2);
        R4 = DM(0, I3);
        COMP(F1, F15);
        IF GE R3 = PASS R0;
        COMP(F1, F15);
        IF GE R4 = PASS R0;
        DM(I2, M2) = R3;
lr1:    DM(I3, M3) = R4;
        RTS (LR);
"""
# ---- Entry 5
G_N_OLD, G_N_NEW = 8, 9                     # gate members: build 11 -> this build
G_LW = 7                                    # the new member; output 7 -> 8
D0_RD, D1_RD = 85, 238
D1_N = 245                                  # DSP1 members after build 3's two appended. Test 13 appended three more
                                            # (248) and failed at boot, as build 4 (246): keep DSP1 at 245 members
D1_RX = (199, 200)                          # the phones menu's filler: duplicate receives of ch 26/27 (as 197/198)
D1_FEED = (6, 7)                            # their new outputs: buffers unused from 197 to 238 (checked)
LINK_L, LINK_R = 2, 3
PORT = 1
# ---- the model blob, Entry 4, Entry 0
SLOT, NAME = 9, "KeyListen"
LABELS = ("Off", "On")
DISPLAY, SHORT = "Key Listen", "Listen"
INT_INPUT_OP, WRITE_OP = 0x0b, 1
N_PAR = KF_N_PAR + 2                        # 8 after build 11
COST_OLD, COST_NEW = KF_COST, 180


def pm_crc(pm, a, n):
    return zlib.crc32(b"".join(pm[a + k].to_bytes(6, 'little') for k in range(n)))


# ---------------------------------------------------------------- Entry 2
def apply_e2(e2):
    w = list(struct.unpack('<%dI' % (len(e2) // 4), e2))
    pm, dm = view(w)
    assert pm_crc(pm, DEAD_LO, DEAD_HI - DEAD_LO) == DEAD_CRC, "the code at 0x8ea06..0x8ea66 is not stock"
    for a, crc in S_CRC.items():
        assert pm_crc(pm, a, 24) == crc, f"the stock stereo bus code at {a:#x} is not stock"
    for a, rec in STOCK_RECS.items():
        if rec:
            assert [dm.get(a + k) for k in range(8)] == rec, f"registry row at {a:#x} is not stock"
    rows = {REG + 8 * k: [dm.get(REG + 8 * k + j, 0) for j in range(8)] for k in range(2256 // 8)}
    # nothing else runs code in the dead range: no other row's code address lies in it
    inside = [hex(r[0]) for a, r in rows.items() if DEAD_LO <= r[5] < DEAD_HI and a not in (LW_REC, LR_REC, 0x2005a0)]
    assert not inside, f"other rows run code in the range: {inside}"
    assert dm.get(0xe3f4e) == SBUS_N, "the stereo bus count is not 12"
    _, ksecs = kernel_free()
    for s in ksecs:
        if s.kind == "pm":
            assert s.addr + len(s.words) <= DEAD_LO or s.addr >= DEAD_HI, "a kernel section lies in the range"
    secs, syms = sasm.assemble(SRC, "key_listen.asm")
    (s,) = secs
    assert s.kind == "pm" and s.addr == DEAD_LO and s.addr + len(s.words) <= DEAD_HI, "the code does not fit"
    ldr = pa.pack_init_l48(s.addr, s.words)
    recs = {LW_REC: [LW_ID] + STOCK_RECS[0x2003e0][1:5] + [syms["LW"]] + STOCK_RECS[0x2003e0][6:],
            LR_REC: [LR_ID] + STOCK_RECS[0x200318][1:5] + [syms["LR"]] + STOCK_RECS[0x200318][6:]}
    for a, rec in recs.items():
        ldr += pa.pack_init_l32(a, rec)
    _, fin = blocks(w)
    w2 = w[:fin] + ldr + w[fin:]
    new = struct.pack('<%dI' % len(w2), *w2)
    assert len(new) <= E2_MAX, f"Entry 2 {len(new):#x} > {E2_MAX:#x}"
    return new, syms, recs, len(s.words), len(e2), len(new)


def simulate(e2_new, syms, recs):
    """Both primitives on the built Entry 2: two gates writing, then the headphone read with the flag off,
    on, and on for part of the samples; registers L1..L12 dirty on entry (the executor never resets them)."""
    w = list(struct.unpack('<%dI' % (len(e2_new) // 4), e2_new))
    pm, dm = view(w)
    assert [dm[LW_REC + k] for k in range(8)] == recs[LW_REC] and [dm[LR_REC + k] for k in range(8)] == recs[LR_REC]
    lw, lr = dm[LW_REC + 5], dm[LR_REC + 5]
    f2b = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
    b2f = lambda b: struct.unpack('<f', struct.pack('<I', b))[0]
    hb, lb = SBUS + SBUS_W * HBUS, LBUS_A
    state, key, out = 0x10000, 0x10100, 0x10200
    mem = dict(dm)
    mem[state] = HBUS
    for k in range(SBUS_W * SBUS_N):
        mem[SBUS + k] = 0
    allowed_common = {0xe3d33}                                       # the stock read's MODE1 save

    def run(entry, mem, b1, b2):
        s = ssim.Sim()
        s.pm.update(pm)
        s.dm.update(mem)
        for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)):
            s.set(0x20 + k, v)
        for k in (1, 2, 3, 12):
            s.set(0x30 + k, 7)                                       # dirty L1, L2, L3, L12
        s.set(0x16, 0x9000)
        s.set(0x17, 0x9000)
        s.set(0x40, state)
        s.set(0x41, b1)
        s.set(0x42, b2)
        ws, wr0 = [], s.wr
        s.wr = lambda a, v: (ws.append(a & 0xffffffff), wr0(a, v))[1]
        n = s.call(entry, limit=10000)
        return s.dm, set(ws), n

    rd = lambda m, a, n=16: [b2f(m.get(a + k, 0)) for k in range(n)]
    n_ins = set()
    keys = [[((g * 29 + k * 7) % 19 - 9) / 11.0 for k in range(16)] for g in range(2)]
    mix = [((k * 13) % 17 - 8) / 9.0 for k in range(32)]
    feed = 0x10e00                                                   # DSP0's key / flag from the links (I1)
    dsp0 = [((k * 5) % 11 - 5) / 7.0 for k in range(16)]
    cases = {"off": (0, None), "one": (1, None), "two": (2, None), "part": (1, "part"),
             "dsp0": (0, "all"), "dsp0+one": (1, "all"), "dsp0 part": (0, "part")}
    for case, (writers, fmode) in cases.items():
        for k, x in enumerate(mix):
            mem[hb + k] = f2b(x)
        mix_r = rd(mem, hb, 32)
        for g in range(writers):
            for k, x in enumerate(keys[g]):
                mem[key + k] = f2b(x)
            mem, ws, n = run(lw, mem, key, 0x10f00)
            n_ins.add(n)
            assert ws <= set(range(lb, lb + SBUS_W)), f"{case}: ListenWrite wrote elsewhere"
        assert rd(mem, lb) == [b2f(f2b(sum(b2f(f2b(keys[g][k])) for g in range(writers)))) for k in range(16)], \
            f"{case}: bus 11 left"
        assert rd(mem, lb + 16) == [float(writers)] * 16, f"{case}: bus 11 right (flag)"
        if case == "part":                                           # flag only on samples 4..9
            for k in range(16):
                mem[lb + 16 + k] = f2b(1.0 if 4 <= k < 10 else 0.0)
        for k in range(16):
            on = fmode == "all" or (fmode == "part" and 2 <= k < 7)
            mem[feed + k] = f2b(dsp0[k] if fmode else 0.0)
            mem[feed + 16 + k] = f2b(1.0 if on else 0.0)
        f32 = lambda x: b2f(f2b(x))
        kk = [f32(a + b) for a, b in zip(rd(mem, lb), rd(mem, feed))]
        flag = [f32(a + b) for a, b in zip(rd(mem, lb + 16), rd(mem, feed + 16))]
        feed_before = rd(mem, feed, 32)
        mem, ws, n = run(lr, mem, feed, out)
        n_ins.add(n)
        got = rd(mem, out, 32)
        want = [kk[k % 16] if flag[k % 16] >= 0.5 else mix_r[k] for k in range(32)]
        assert got == want, f"{case}: the headphone read\n{got}\n{want}"
        assert rd(mem, hb, 32) == [0.0] * 32 and rd(mem, lb, 32) == [0.0] * 32, f"{case}: a bus was not zeroed"
        assert rd(mem, feed, 32) == feed_before, f"{case}: ListenRead changed its input"
        assert ws <= set(range(hb, hb + 32)) | set(range(lb, lb + 32)) | set(range(out, out + 32)) | allowed_common, \
            f"{case}: ListenRead wrote elsewhere: {sorted(hex(a) for a in ws - set(range(out, out + 32)))[:8]}"
    return max(n_ins)


# ---------------------------------------------------------------- Entry 5, Blob 0
def check_feed_buffers(b0, d1):
    """Buffers 6/7 in DSP1's own graph: nothing touches them between the receives (199/200) and ListenRead (238),
    and every other reader of them is preceded, in the same period, by a writer other than 199/200 (so the feed
    never reaches anything stale)."""
    io = lambda r, k: [b0[r[k + 1] + j] for j in range(r[k])]
    assert header(b0, DSP1)[1][1] > max(D1_FEED), "DSP1 has fewer buffers"
    for b in D1_FEED:
        for i in range(D1_RX[1] + 1, D1_RD):
            assert b not in io(d1[i], 7) + io(d1[i], 9), f"DSP1 member {i} uses buffer {b}"
        writers = [i for i, r in enumerate(d1) if b in io(r, 9)]
        for i, r in enumerate(d1):
            if b in io(r, 7) and i != D1_RD:
                prev = [j for j in writers if j < i]
                assert prev and prev[-1] not in D1_RX, f"DSP1 member {i} reads buffer {b} without its own writer first"


def apply_b0(b0):
    nb = list(b0)
    add = []
    base = len(nb)

    def put(words):
        o = base + len(add)
        add.extend(words)
        return o

    # DSP0: member 85 reads bus 11 instead of 1 (a new init list; stock lists may be shared)
    d0 = table(b0, DSP0)
    r85 = d0[D0_RD]
    assert r85[6] == ST_READ and init_list(b0, r85) == [1, 1], "DSP0 member 85 is not the stereo bus 1 read"
    assert [(d0[k][6], init_list(b0, d0[k])) for k in (86, 87)] == [(LINK_SEND, [1, LINK_L]), (LINK_SEND, [1, LINK_R])]
    _, h0 = header(b0, DSP0)
    nb[h0[3] + 20 * D0_RD + 12] = put([1, LBUS])
    # DSP1: member 238 -> ListenRead with links 2/3 as its input; no member added
    d1 = table(b0, DSP1)
    assert len(d1) == D1_N, f"DSP1 has {len(d1)} members, not {D1_N}"
    r238 = d1[D1_RD]
    assert r238[6] == ST_READ and init_list(b0, r238) == [1, HBUS], "DSP1 member 238 is not the headphone bus read"
    assert d1[239][6] == 0x80 and d1[241][6] == 0x2aab, "238 does not feed the headphone gains / outputs"
    io = lambda r, k: [b0[r[k + 1] + j] for j in range(r[k])]
    # 199/200: the phones menu's filler, duplicate receives of 26/27 (same buffers as 197/198, overwritten
    # with the same data). They now receive links 2/3 into buffers 6/7, which ListenRead takes as input.
    for k, ch, src in ((D1_RX[0], 26, 197), (D1_RX[1], 27, 198)):
        assert d1[k][6] == LINK_RECV and init_list(b0, d1[k]) == [1, ch] and d1[k][1] == 0, f"DSP1 {k} is not the filler"
        assert d1[src][6] == LINK_RECV and init_list(b0, d1[src]) == [1, ch] and io(d1[src], 9) == io(d1[k], 9)
    assert io(d1[D1_RX[0]], 9) == [4] and io(d1[D1_RX[1]], 9) == [5] and io(d1[201], 7) == [4, 5]
    check_feed_buffers(b0, d1)
    _, h1 = header(b0, DSP1)
    at = lambda k, f: h1[3] + 20 * k + f
    for k, ch, buf in ((D1_RX[0], LINK_L, D1_FEED[0]), (D1_RX[1], LINK_R, D1_FEED[1])):
        nb[at(k, 12)] = put([1, ch])
        nb[at(k, 10)] = put([buf])
    nb[at(D1_RD, 6)] = LR_ID
    assert d1[D1_RD][7] == 0
    nb[at(D1_RD, 7)], nb[at(D1_RD, 8)] = 2, put(list(D1_FEED))
    # the gate: ListenWrite as member 7, enabled by root port 1; output -> 8
    g = table(b0, GATE)
    assert [r[6] for r in g] == [0, 0, PEEK, BIQUAD, BIQUAD, CORE, 0x80, 0], "the gate is not build 11's"
    _, hg = header(b0, GATE)
    assert hg[0] == 1 and hg[1] == 2 and hg[2] == G_N_OLD, f"gate header {hg}"
    assert g[7][4] == 8, "member 7 is not the output"
    lw = list(d1[201])                                     # template: DSP1's stereo bus write record
    assert lw[6] == ST_WRITE and lw[4] == 0
    lw[0] = lw[5] = G_LW
    lw[6] = LW_ID
    lw[7], lw[8] = 1, g[1][10]                             # in [1]: the key (the tap's out list, [1])
    assert b0[g[1][10]] == 1 and g[1][9] == 1
    lw[9] = 0
    lw[12] = put([1, LBUS])
    port = put([2 * PORT, 0])                              # {2 * port, 0}: root port 1
    lw[1], lw[2] = 3, put([2, port, 0])                    # one enable, as the Peek's
    assert lw[13:16] == [1, 0, 0]
    outm = list(g[7])
    outm[0] = outm[5] = G_LW + 1
    tg = put([w for r in g[:7] + [lw, outm] for w in r])
    nb += add
    og, _ = header(nb, GATE)
    nb[og], nb[og + 2], nb[og + 3] = 2, G_N_NEW, tg
    return nb


def verify_b0(b0, nb):
    pa.sharc_blob0_check(nb, max_words=BLOB0_CAP)
    heap = [max(sums(b0, gr)[i] for gr in GRAPHS) for i in (0, 1)]
    assert all(max(sums(nb, gr)[i] for gr in GRAPHS) <= heap[i] for i in (0, 1)), "the heaps would have to grow"
    assert sums(nb, DSP0) == sums(b0, DSP0)
    assert sums(nb, DSP1) == sums(b0, DSP1)
    for c in range(0x600000, 0x600000 + nb[0xf]):          # no composite grows past what already boots
        try:
            no, nn = header(b0, c)[1][2], header(nb, c)[1][2]
        except Exception:
            continue
        assert nn == no or (c == GATE and nn == G_N_NEW), f"{c:#x} member count {no} -> {nn}"
    d0o, d0n = table(b0, DSP0), table(nb, DSP0)
    assert [r for k, r in enumerate(d0n) if r != d0o[k]] == [d0n[D0_RD]] and init_list(nb, d0n[D0_RD]) == [1, LBUS]
    d1o, d1n = table(b0, DSP1), table(nb, DSP1)
    io = lambda r, k: [nb[r[k + 1] + j] for j in range(r[k])]
    assert len(d1n) == D1_N and header(nb, DSP1)[1] == header(b0, DSP1)[1]
    assert [k for k in range(D1_N) if d1n[k] != d1o[k]] == [D1_RX[0], D1_RX[1], D1_RD]
    for k, ch, buf in ((D1_RX[0], LINK_L, D1_FEED[0]), (D1_RX[1], LINK_R, D1_FEED[1])):
        r, o = d1n[k], d1o[k]
        assert r[6] == LINK_RECV and init_list(nb, r) == [1, ch] and io(r, 9) == [buf] and io(r, 7) == []
        assert r[:10] + r[11:12] + r[13:] == o[:10] + o[11:12] + o[13:]
    r, o = d1n[D1_RD], d1o[D1_RD]
    assert r[6] == LR_ID and io(r, 7) == list(D1_FEED) and io(r, 9) == [4, 5] and init_list(nb, r) == [1, HBUS]
    assert r[:6] + r[9:] == o[:6] + o[9:]
    check_feed_buffers(nb, d1n)
    go, gn = table(b0, GATE), table(nb, GATE)
    assert gn[:7] == go[:7] and gn[8][:5] + gn[8][6:] == [8] + go[7][1:5] + go[7][6:] and gn[8][5] == 8
    lw = gn[7]
    assert lw[6] == LW_ID and io(lw, 7) == [1] and io(lw, 9) == [] and init_list(nb, lw) == [1, LBUS]
    assert lw[1] == 3 and nb[lw[2]: lw[2] + 3][0] == 2 and nb[nb[lw[2] + 1]: nb[lw[2] + 1] + 2] == [2 * PORT, 0]
    assert header(nb, GATE)[1][:3] == [2, 2, G_N_NEW]
    # stereo bus 11: on each DSP one reader (DSP0 85, DSP1 238 = ListenRead) and its writers
    users = {}
    for c in range(0x600000, 0x600000 + nb[0xf]):
        try:
            tt = table(nb, c)
        except Exception:
            continue
        for k, r in enumerate(tt):
            if r[4] == 0 and r[6] in (ST_READ, ST_WRITE, LW_ID, LR_ID) and init_list(nb, r)[1:] == [LBUS]:
                users.setdefault(r[6], []).append((c, k))
    assert users == {ST_READ: [(DSP0, D0_RD)], LW_ID: [(GATE, G_LW)]}, users
    for c in range(0x600000, 0x600000 + nb[0xf]):
        try:
            tt = table(nb, c)
        except Exception:
            continue
        for k, r in enumerate(tt):
            if r[4] == 0 and r[6] in (LR_ID, LW_ID, 0x104):
                assert (c, k) in ((DSP1, D1_RD), (GATE, G_LW)), f"{c:#x} member {k} uses {r[6]:#x}"


# ---------------------------------------------------------------- the model blob
def apply_blob(words):
    x = mb.Blob.load(words)
    pm = x.pm
    nodes, edges = pmenu.tables(pm)
    a, d, e = pm[0], pm[6], pm[8]
    nA, nC, nD, nE = pm[18], pm[20], pm[21], pm[22]
    ct = [pm[pm[4] + 4 * k: pm[4] + 4 * k + 4] for k in range(nC)]
    dt = [pm[d + 4 * k: d + 4 * k + 4] for k in range(nD)]
    et = [pm[e + 4 * k: e + 4 * k + 4] for k in range(nE)]
    nodes = [pm[a + 10 * k: a + 10 * k + 10] for k in range(nA)]
    assert sorted(r[2] for r in dt) == list(range(1, N_PAR + 1)), "slot map is not slots 1..8"
    keyn = [k for k, r in ((r[0], r) for r in dt) if r[2] == 6]
    (kn,) = keyn
    assert nodes[kn][3] == INT_INPUT_OP, "the Key input is not an int input"
    (kw,) = [t for f, t, _, _ in edges if f == kn]
    assert nodes[kw][3] == WRITE_OP and x.value(pm[nodes[kw][0]]) == [0] and pm[nodes[kw][0] + 1: nodes[kw][0] + 3] == [0, 0]
    root = x.array([0])
    data = len(pm)
    pm += [root, PORT, 0]                                    # writer data: root port 1
    x.map_refs.append(data)
    x.reloc_order.append(("m", data))
    i, wi = len(nodes), len(nodes) + 1
    nodes.append([nodes[kn][0], 0, i] + list(nodes[kn][3:]))
    dt.append([i, len(et), SLOT, 0])
    et.append([i, len(et), len(et), 0])
    nodes.append([data, 0, wi] + list(nodes[kw][3:]))
    ct.append([i, wi, 0, 0])
    pm[0] = len(pm)
    pm += [w for nd in nodes for w in nd]
    pm[4] = len(pm)
    pm += [w for r in ct for w in r]
    pm[6] = len(pm)
    pm += [w for r in dt for w in r]
    pm[8] = len(pm)
    pm += [w for r in et for w in r]
    pm[18], pm[20], pm[21], pm[22] = len(nodes), len(ct), len(dt), len(et)
    member_table(pm, pm[23])                                 # the (empty) member table moves to the end again
    pm[12:18] = pmenu.pmap_sizes(pm)
    for pid, kind in ((SLOT, 1), (PORT, 2)):                 # Key Listen = 0 (Off), root port 1 = 0 (off)
        x.reloc_order.append(("p", len(x.pins)))
        x.pins.append([root, pid, x.value_array([0]), kind])
    return x.dump()


def evaluate_listen(words):
    """The writer of root port 1 and its single input, the slot 9 int input."""
    x = mb.Blob.load(words)
    pm = x.pm
    nodes, edges = pmenu.tables(pm)
    w = [k for k, nd in enumerate(nodes) if nd[3] == WRITE_OP and nd[0] in x.map_refs
         and x.value(pm[nd[0]]) == [0] and pm[nd[0] + 1: nd[0] + 3] == [PORT, 0]]
    assert len(w) == 1
    src = [f for f, t, _, _ in edges if t == w[0]]
    assert len(src) == 1 and nodes[src[0]][3] == INT_INPUT_OP
    dts = [pm[pm[6] + 4 * k: pm[6] + 4 * k + 4] for k in range(pm[21])]
    assert [r[2] for r in dts if r[0] == src[0]] == [SLOT]


def verify_blob(old_words, new_words):
    old, new = mb.Blob.load(old_words), mb.Blob.load(new_words)
    assert new.dump() == new_words, "the new blob does not round-trip"
    assert not mb.stock_rules(new), f"the gate blob breaks the stock array rules: {mb.stock_rules(new)}"
    for key in (0, 1):
        assert evaluate_key(new_words, key) == key
    evaluate_listen(new_words)
    so, sn = mb.semantic(old), mb.semantic(new)
    assert sn[2] == so[2] and sn[7] == so[7], "tree or sub list changed"
    assert sn[5][:len(so[5])] == so[5] and sn[5][len(so[5]):] == [((0,), SLOT, (0,), 1), ((0,), PORT, (0,), 2)]
    po, pn = old.pm, new.pm
    nodes_o, edges_o = pmenu.tables(po)
    nodes_n, edges_n = pmenu.tables(pn)
    assert len(nodes_n) == len(nodes_o) + 2 and edges_n[:len(edges_o)] == edges_o
    dat = lambda x, nd: ([("ref", tuple(x.value(x.pm[nd[0]])))] + x.pm[nd[0] + 1: nd[0] + 3]) if nd[0] in x.map_refs \
        else x.pm[nd[0]: nd[0] + 4]
    assert [dat(old, nd) for nd in nodes_o] == [dat(new, nd) for nd in nodes_n[:len(nodes_o)]], "old nodes' data"
    assert [nd[1:] for nd in nodes_o] == [nd[1:] for nd in nodes_n[:len(nodes_o)]]
    assert pn[23] == po[23] and pn[10] == pn[8] + 4 * pn[22] and len(pn) == pn[10] + 8 * pn[23] and not any(pn[pn[10]:])


# ---------------------------------------------------------------- Entry 4
def apply_e4(e4):
    e = bytearray(e4)
    h = list(struct.unpack_from('<10I', e, 0))
    db = pa.parse_entry3_full(bytes(e))
    m = pa.find_model(db, MODEL)
    w = list(m['words'])
    assert (w[6], w[7]) == (N_PAR, N_PAR) and [p['slot'] for p in m['params']] == list(range(1, N_PAR + 1))
    assert [p['name'] for p in m['params']][-3:] == ["Key", "KeyLowCut", "KeyHighCut"]
    idx = {}
    for i, s in enumerate(db['strings']):
        idx.setdefault(s, i)
    for s in ("displayType", "list", "displayName", "displayNameShort", "0", "1") + LABELS:
        assert s in idx, s
    so = h[3]
    nstr, slen = struct.unpack_from('<2I', e, so)
    recs = bytes(e[so + 8: so + 8 + 12 * nstr])
    data = bytes(e[so + 8 + 12 * nstr: so + slen])
    assert slen == h[5] and zlib.crc32(bytes(e[so: so + slen])) & 0xffffffff == h[4], "string section header"
    for s in (NAME, NAME + "State", DISPLAY, SHORT):
        if s in idx:
            assert s in (DISPLAY, SHORT), f"string {s!r} exists already"
            continue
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
    tail = bytearray()
    meta = [("displayName", DISPLAY), ("displayNameShort", SHORT), ("displayType", "list")] + \
        [(str(k), s) for k, s in enumerate(LABELS)]
    meta_off = base
    tail += b''.join(struct.pack('<3I', idx[k], 7, idx[v]) for k, v in meta)
    st = [struct.unpack_from('<5I', e, w[10] + 20 * k) for k in range(N_PAR)]
    assert [s[4] for s in st] == list(range(N_PAR))
    key_st = st[5]                                           # Key's state record (an int list, as this one)
    w[10] = base + len(tail)
    tail += bytes(e[m['words'][10]: m['words'][10] + 20 * N_PAR]) + \
        struct.pack('<5I', key_st[0], key_st[1], idx[NAME + "State"], key_st[3], N_PAR)
    key_p = struct.unpack_from('<5I3i', e, m['words'][11] + 32 * 5)
    assert key_p[2] == idx["Key"] and key_p[4] == 6 and key_p[5:] == (0, 1, 0), f"the Key record {key_p}"
    w[11] = base + len(tail)
    tail += bytes(e[m['words'][11]: m['words'][11] + 32 * N_PAR]) + \
        struct.pack('<5I3i', len(meta), meta_off, idx[NAME], key_p[3], SLOT, 0, len(LABELS) - 1, 0)
    w[6], w[7] = N_PAR + 1, N_PAR + 1
    e += tail
    struct.pack_into('<14I', e, m['off'], *w)
    h[2] = len(e)
    struct.pack_into('<10I', e, 0, *h)
    return bytes(e), m['words'][2]


def verify_e4(old, new):
    a, b = pa.parse_entry3_full(old), pa.parse_entry3_full(new)
    assert len(a['models']) == len(b['models'])
    for ma, mbm in zip(a['models'], b['models']):
        if ma['name'] != MODEL:
            assert repr(ma['params']) == repr(mbm['params']) and ma['meta'] == mbm['meta'], ma['name']
            continue
        nooff = lambda ps: repr([{k: v for k, v in p.items() if k != 'off'} for p in ps])
        assert nooff(mbm['params'][:N_PAR]) == nooff(ma['params'])
        p = mbm['params'][-1]
        k = ma['params'][5]
        assert p['name'] == NAME and p['slot'] == SLOT and (p['type'], p['min'], p['default']) == (k['type'], 0, 0)
        assert p['meta'] == {'displayName': DISPLAY, 'displayNameShort': SHORT, 'displayType': 'list',
                             '0': 'Off', '1': 'On'}, p['meta']
    assert b['strings'][:len(a['strings'])] == a['strings']


# ---------------------------------------------------------------- Entry 0
def apply_e0(e0, name_idx):
    im = smain.Image(e0)
    tab = im.u32(smain.TAB2_BASE_PTR)
    n = pa._decode_thumb_movw(im.rd(smain.TAB2_CNT_INSN, 4))[1]
    rows = [tab + 44 * i for i in range(n) if im.u32(tab + 44 * i) == name_idx]
    assert len(rows) == 1
    assert struct.unpack('<3I', im.rd(rows[0] + 24, 12)) == (N_PAR,) * 3
    im.wr(rows[0] + 24, struct.pack('<3I', *(N_PAR + 1,) * 3))
    t1 = im.u32(smain.TAB1_BASE_PTRS[0])
    n1 = pa._decode_thumb_movw(im.rd(smain.TAB1_CNT_INSN, 4))[1]
    r1 = [t1 + 12 * i for i in range(n1) if im.u32(t1 + 12 * i) == name_idx]
    assert len(r1) == 1 and im.u32(r1[0] + 8) == COST_OLD, "the gate's DSP cost is not build 11's"
    im.wr(r1[0] + 8, struct.pack('<I', COST_NEW))
    new = bytes(im.b)
    diff = [i for i in range(len(e0)) if e0[i] != new[i]]
    assert len(diff) <= 12 + 4
    return new, rows[0], r1[0]


# ---------------------------------------------------------------- the stage
def main():
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")]
    data, _ = pa.load_l6ia_from_any(src)
    ents = l6ia.parse(data)
    e2 = data[ents[E_DSP]['payload_off']: ents[E_DSP]['payload_off'] + ents[E_DSP]['payload_len']]
    new2, syms, recs, n_code, n_old2, n_new2 = apply_e2(e2)
    n_ins = simulate(new2, syms, recs)
    e4 = pa.get_entry_swapped(data, E_DB)
    e5 = pa.get_entry_swapped(data, E_GL)
    e0 = pa.get_entry_swapped(data, E_MAIN)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    l0, o0 = t2.directory(w)[0]
    b0 = w[o0: o0 + l0]
    nb0 = apply_b0(b0)
    verify_b0(b0, nb0)
    out = pmenu.replace_blob(w, 0, nb0)
    k = pa.find_model(pa.parse_entry3_full(e4), MODEL)['blob_index']
    lk, ok = t2.directory(out)[k]
    blob = out[ok: ok + lk]
    assert blob[blob[2] + 1] == GATE, f"blob {k} is not the Hard Gate Mono's"
    nblob = apply_blob(blob)
    verify_blob(blob, nblob)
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
    verify_e4(e4, new4)
    new0, row2, row1 = apply_e0(e0, name_idx)
    img, _, _ = l6ia.rebuild_archive(data, {E_DSP: l6ia.swap32(new2), E_GL: new5, E_DB: new4, E_MAIN: new0})
    e = l6ia.parse(img)[E_DSP]
    assert img[e['payload_off']: e['payload_off'] + e['payload_len']] == new2
    assert pa.get_entry_swapped(img, E_GL) == new5 and pa.get_entry_swapped(img, E_DB) == new4
    assert pa.get_entry_swapped(img, E_COPY) == pa.get_entry_swapped(data, E_COPY), "Entry 1 changed"
    for j in range(3, 16):
        if j in (E_DB, E_GL):
            continue
        try:
            assert pa.get_entry_swapped(img, j) == pa.get_entry_swapped(data, j), f"Entry {j} changed"
        except IndexError:
            break
    open(dst, "wb").write(img)
    print(f"key-listen: ListenWrite {LW_ID:#x} @ {syms['LW']:#x}, ListenRead {LR_ID:#x} @ {syms['LR']:#x} "
          f"({n_code} instructions in stock 0x20f/0x105/0x104's {DEAD_LO:#x}..{DEAD_HI:#x}); rows {LW_REC:#x}, {LR_REC:#x}")
    print(f"key-listen: simulator on the built Entry 2 PASS (listen off, one / two DSP1 gates, DSP0 feed alone and with a "
          f"DSP1 gate, flags on part of the samples; buses zeroed; dirty L registers; at most {n_ins} instructions a call)")
    print(f"key-listen: {MODEL} member {G_LW} ListenWrite (buffer 1 -> stereo bus {LBUS}, root port {PORT}); DSP0 member "
          f"{D0_RD} reads bus {LBUS} (-> link {LINK_L}/{LINK_R}); DSP1 {D1_RX[0]}/{D1_RX[1]} (filler) "
          f"receive {LINK_L}/{LINK_R} -> buffers {D1_FEED}, member {D1_RD} -> ListenRead of them + bus {LBUS}; DSP1 stays {D1_N} members")
    print(f"key-listen: blob {k} {lk} -> {len(nblob)} words; Entry 4 {NAME} slot {SLOT} ({DISPLAY} / {SHORT}, Off / On); "
          f"Entry 0 Table 2 row {row2:#x} {N_PAR} -> {N_PAR + 1}, Table 1 row {row1:#x} cost {COST_OLD} -> {COST_NEW}")
    print(f"Entry 2: {n_old2:#x} -> {n_new2:#x} bytes ({E2_MAX - n_new2} spare)")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
