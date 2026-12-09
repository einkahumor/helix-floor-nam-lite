#!/usr/bin/env python3
"""TEST build 3 stage: Hard Gate Mono with a Key parameter, Self / DI, on both DSPs
(docs/GATE_KEY_TEST2.md, "Build 3"). Run after stage_phones_menu (it relies on that stage's DSP1 table).

Build 2 (members 22/112/113/140 swapped) failed on path 1: DSP0's system graph read mono bus 8 at
member 140, and the gate then got nothing (stock never has two readers on one bus). Build 3 keeps
bus 8 with one writer per DSP and no reader in either system graph, as DSP1 already was:

Entry 5, Blob 0:
  DSP0 (0x600000), the same members, DM -1: five records change primitive (140..142 stay stock)
      22  Mic -> mono bus 8 write      -> link send ch 28 (113's primitive)
      112 mono bus 8 read              -> Mic_In raw (143's primitive) -> buffer 0
      113 link send ch 28              -> link send ch 32 (144's primitive)
      143 Mic_In raw -> buffer 0       -> the same, into buffer 1 (unused there)
      144 link send ch 32              -> mono bus 8 write of buffer 0 = the guitar 140/141 left there
  (Link channel 32, the raw Mic, has no receiver in any composite; it is still sent, from 113.)
  DSP1 (0x600001): two members appended: link receive ch 29 -> mono bus 8 write.
  --multi (build 4, docs/GATE_KEY_TEST4.md): any number of DI-keyed gates per DSP. A bus read empties the
  bus and a write adds to it, so each keyed gate writes its key straight back (member 3, same enable),
  and each system graph drains bus 8 right before its writer: DSP0 member 143 becomes a bus 8 read into
  buffer 1 (DM back to stock); DSP1 gets three members (drain, receive ch 29, write).
  Hard Gate Mono (0x6000e0): a mono bus 8 read into buffer 1 inserted as member 2, enabled by
      root port 0 (a new root port); core, Level and output become members 3, 4, 5.
Entry 5, the gate's model blob: paths and node tree renumbered; parameter map: an int input for slot 6
  (Key) feeding a writer of root port 0; root defaults Key = 0, port 0 = 0.
Entry 4: the Key parameter (slot 6, int list Self / DI, default 0) and its state; strings "Self", "DI".
Entry 0: the model's UI Model Info Table row counts 6 parameters.

usage: stage_gate_key2.py <in.l6ia> <out.l6ia>
"""
import struct
import sys
import zlib

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
from stage_model import BLOB0_CAP  # noqa: E402
from stage_slots import sums, GRAPHS  # noqa: E402
import stage_phones_ret34b as t2  # noqa: E402
import stage_phones_menu as pmenu  # noqa: E402
import stage_main as smain  # noqa: E402

E_MAIN, E_COPY, E_DB, E_GL = 0, 1, 4, 5
MODEL = "HD2_GateHardGateMono"
GATE, DSP0, DSP1, FXRET = 0x6000e0, 0x600000, 0x600001, 0x600037
BUS = 8
GUITAR_IN, LINK_SEND, LINK_RECV, MONO_W, MONO_R, CORE = 0x2a94, 0x232a, 0x232b, 0x25e6, 0x2618, 0x23f0
MIC_IN = 0x2a96
SWAP = {22: 113, 112: 143, 113: 144, 144: 22}          # member -> the stock member whose primitive it takes
SWAP_STOCK = {22: (MONO_W, [1, BUS]), 112: (MONO_R, [1, BUS]), 113: (LINK_SEND, [1, 28]),
              143: (MIC_IN, [1, 0]), 144: (LINK_SEND, [1, 32])}
MIC_TO_B1 = 143                                        # keeps its primitive; output list -> 137's [1]
CHANGED = sorted(set(SWAP) | {MIC_TO_B1})
# Build 4 (--multi, docs/GATE_KEY_TEST4.md): pass-along in the gate, a drain before each system writer
MULTI = "--multi" in sys.argv
FXSEND = 0x6000e2                                      # FX Send block: member 8 writes a mono bus from a block
G_RD, G_WB = 2, 3                                      # the gate's bus 8 read and (multi) write-back members
G_N = 7 if MULTI else 6
DSP1_N = 243                                           # after stage_phones_menu
KEY_SLOT, KEY_NAME, KEY_LABELS = 6, "Key", ("Self", "DI")
N_PAR = 5
INT_INPUT_OP, WRITE_OP = 0x0b, 1


# ---------------------------------------------------------------- Blob 0 helpers
def header(b0, comp):
    o = b0[0x10] + 7 * (comp - 0x600000)
    return o, list(b0[o: o + 7])


def table(b0, comp):
    _, h = header(b0, comp)
    return [list(b0[h[3] + 20 * m: h[3] + 20 * m + 20]) for m in range(h[2])]


def init_list(b0, r):
    return list(b0[r[12]: r[12] + 2 * r[11]])


def conns(b0, r):
    return [list(b0[r[2] + 3 * k: r[2] + 3 * k + 3]) for k in range(r[1] // 2)]


def take_primitive(r, tmpl):
    """r running tmpl's primitive with tmpl's init list and sizes; index, enables and buffers stay r's."""
    assert r[4] == tmpl[4] == 0 and (r[7], r[9]) == (tmpl[7], tmpl[9]), "not the same shape"
    n = list(r)
    n[6], n[11], n[12] = tmpl[6], tmpl[11], tmpl[12]
    n[13:20] = tmpl[13:20]
    return n


# ---------------------------------------------------------------- Blob 0
def check_stock_b0(b0):
    d0 = table(b0, DSP0)
    for m, (typ, init) in SWAP_STOCK.items():
        assert d0[m][6] == typ and init_list(b0, d0[m]) == init and d0[m][4] == 0, f"DSP0 member {m}"
    assert all(d0[m][1] == 0 for m in CHANGED), "a changed member has an enable"
    io = lambda r, k: [b0[r[k + 1] + j] for j in range(r[k])]
    assert io(d0[22], 7) == [10] and io(d0[112], 9) == [0] and io(d0[113], 7) == [0]
    assert io(d0[143], 9) == [0] and io(d0[144], 7) == [0] and io(d0[137], 9) == [1]
    # the guitar in buffer 0 from 140 (or the Variax via 141) to 144, nothing else writing it in between
    assert d0[140][6] == GUITAR_IN and io(d0[140], 9) == [0] and io(d0[141], 9) == [0] and d0[141][4] == 1
    assert d0[142][6] == LINK_SEND and init_list(b0, d0[142]) == [1, 29] and io(d0[142], 7) == [0]
    # buffer 1 after 143: not read by any later member before one writes it
    for r in d0[144:]:
        if 1 in io(r, 9):
            break
        assert 1 not in io(r, 7), f"buffer 1 read by member {r[0]}"
    # nothing receives channel 32 (the raw Mic), in any composite
    for c in range(b0[0xf]):
        for r in table(b0, 0x600000 + c):
            assert not (r[4] == 0 and r[6] == LINK_RECV and init_list(b0, r) == [1, 32]), f"ch 32 received in {0x600000 + c:#x}"
    _, h1 = header(b0, DSP1)
    assert h1[2] == DSP1_N, "DSP1 is not the headphones-menu table (243 members)"
    d1 = table(b0, DSP1)
    assert d1[45][6] == LINK_RECV and init_list(b0, d1[45]) == [1, 20] and d1[45][1] == 0
    assert d1[46][6] == MONO_W and init_list(b0, d1[46]) == [1, 0] and d1[46][1] == 0
    _, hg = header(b0, GATE)
    assert hg[:3] == [0, 2, 5], f"gate header {hg}"
    g = table(b0, GATE)
    assert [r[6] for r in g] == [0, 0, CORE, 0x80, 0] and [r[4] for r in g] == [4, 1, 0, 0, 8], "gate members"
    assert all(r[0] == r[5] == k for k, r in enumerate(g)), "gate member indices"
    if MULTI:
        fs = table(b0, FXSEND)
        assert fs[8][6] == MONO_W and fs[8][1] == 0 and fs[8][7] == 1 and fs[8][9] == 0, "FX Send's bus write"
        d1s = table(b0, DSP1)
        assert d1s[202][6] == MONO_R and d1s[202][1] == 0 and d1s[202][7] == 0 and d1s[202][9] == 1
        # DSP1 buffer 0 after member 229 (the drain and the receive overwrite it): nobody reads it
        io1 = lambda r, k: [b0[r[k + 1] + j] for j in range(r[k])]
        assert all(0 not in io1(r, 7) for r in d1s[230:]), "DSP1 buffer 0 read after 229"
    tmpl = [r for r in table(b0, FXRET) if r[6] == MONO_R]
    assert tmpl and tmpl[0][1] == 0 and tmpl[0][7] == 0 and tmpl[0][9] == 1, "FX return block's bus read"
    return tmpl[0]


def bus8_users(b0):
    """(writers, readers) of mono bus 8 per system graph, nested composites included."""
    out = {}
    for top in GRAPHS:
        w, r = [], []

        def walk(comp, where):
            for k, m in enumerate(table(b0, comp)):
                if m[4] == 0 and 0x600000 <= m[6] < 0x601000:
                    walk(m[6], where + [k])
                elif m[6] in (MONO_W, MONO_R) and init_list(b0, m) == [1, BUS]:
                    (w if m[6] == MONO_W else r).append(tuple(where + [k]))
        walk(top, [])
        out[top] = (w, r)
    return out


def links(b0, comp, typ, ch):
    return [k for k, m in enumerate(table(b0, comp)) if m[6] == typ and init_list(b0, m) == [1, ch]]


def apply_b0(b0):
    """New Blob 0 words (appended tables and lists; DSP0's four records in place)."""
    tmpl = check_stock_b0(b0)
    nb = list(b0)
    _, h0 = header(b0, DSP0)
    d0 = table(b0, DSP0)
    for m, src in SWAP.items():
        nb[h0[3] + 20 * m: h0[3] + 20 * m + 20] = take_primitive(d0[m], d0[src])
    if MULTI:                                          # 143 = the drain: bus 8 read -> buffer 1
        nb[h0[3] + 20 * MIC_TO_B1: h0[3] + 20 * MIC_TO_B1 + 20] = take_primitive(d0[MIC_TO_B1], d0[112])
    nb[h0[3] + 20 * MIC_TO_B1 + 10] = d0[137][10]       # 143's output list -> [1]

    add = []
    base = len(nb)

    def put(words):
        o = base + len(add)
        add.extend(words)
        return o

    # DSP1: receive ch 29 -> buffer 0 -> mono bus 8, appended after the headphones-menu table
    d1 = table(b0, DSP1)
    rx, wr = list(d1[45]), list(d1[46])
    tail = [rx, wr]
    if MULTI:                                          # the drain: bus 8 read -> buffer 0, before the receive
        dr = list(d1[202])
        dr[10] = rx[10]                                # out list [0]
        dr[12] = put([1, BUS])
        tail = [dr, rx, wr]
    for k, r in enumerate(tail):
        r[0] = r[5] = DSP1_N + k
    rx[12] = put([1, 29])
    wr[12] = put([1, BUS])
    t1 = put([w for r in d1 + tail for w in r])
    # the gate: member 2 = bus 8 read -> buffer 1, enabled by root port 0
    g = table(b0, GATE)
    rd = list(tmpl)
    rd[0] = rd[5] = 2
    rd[10] = g[1][10]                                  # out list [1] (the tap's)
    rd[12] = put([1, BUS])
    port = put([0, 0])                                 # {2 * port, 0}: root port 0
    rd[1], rd[2] = 3, put([2, port, 0])                # one enable (as AM Ring Mod's member 4)
    new = [rd]
    if MULTI:                                          # member 3: write buffer 1 back to bus 8, same enable
        wb = list(table(b0, FXSEND)[8])
        wb[0] = wb[5] = G_WB
        wb[8] = g[1][10]                               # in list [1]
        wb[12] = put([1, BUS])
        wb[1], wb[2] = 3, put([2, port, 0])
        new.append(wb)
    moved = []
    for k, r in enumerate(g[2:]):
        r = list(r)
        r[0] = r[5] = k + 2 + len(new)
        moved.append(r)
    tg = put([w for r in g[:2] + new + moved for w in r])
    nb += add

    o1, _ = header(nb, DSP1)
    nb[o1 + 2], nb[o1 + 3] = DSP1_N + len(tail), t1
    og, _ = header(nb, GATE)
    nb[og], nb[og + 2], nb[og + 3] = 1, G_N, tg
    return nb


def verify_b0(b0, nb, heap):
    pa.sharc_blob0_check(nb, max_words=BLOB0_CAP)
    s0, s1 = sums(b0, DSP0), sums(b0, DSP1)
    n0, n1 = sums(nb, DSP0), sums(nb, DSP1)
    nt = 3 if MULTI else 2
    assert n0 == [s0[0] - (0 if MULTI else 1), s0[1], s0[2]], f"DSP0 sums {s0} -> {n0}"
    assert n1 == [s1[0] + nt, s1[1], s1[2]], f"DSP1 sums {s1} -> {n1}"
    assert all(max(sums(nb, g)[i] for g in GRAPHS) <= heap[i] for i in (0, 1)), "the heaps would have to grow"
    # DSP0: only the four records; DSP1: stock table + 2
    _, h0 = header(nb, DSP0)
    a, b = table(b0, DSP0), table(nb, DSP0)
    assert [k for k in range(len(a)) if a[k] != b[k]] == CHANGED
    io = lambda r, k: [nb[r[k + 1] + j] for j in range(r[k])]
    t143 = MONO_R if MULTI else MIC_IN
    assert [r[6] for r in (b[22], b[112], b[113], b[143], b[144])] == [LINK_SEND, MIC_IN, LINK_SEND, t143, MONO_W]
    assert [init_list(nb, r) for r in (b[22], b[112], b[113], b[143], b[144])] == \
        [[1, 28], [1, 0], [1, 32], [1, BUS if MULTI else 0], [1, BUS]]
    assert [io(b[22], 7), io(b[112], 9), io(b[113], 7), io(b[143], 9), io(b[144], 7)] == [[10], [0], [0], [1], [0]]
    if not MULTI:
        assert b[143][:10] + b[143][11:] == a[143][:10] + a[143][11:], "143: only its output list"
    assert b[143][1] == 0 and b[143][7] == 0, "143: no enable, no input"
    assert all(b[k] == a[k] for k in (137, 140, 141, 142)), "the guitar source and ch 29 stay stock"
    a1, b1 = table(b0, DSP1), table(nb, DSP1)
    tt, ti = ([MONO_R, LINK_RECV, MONO_W], [[1, BUS], [1, 29], [1, BUS]]) if MULTI else \
        ([LINK_RECV, MONO_W], [[1, 29], [1, BUS]])
    assert b1[:DSP1_N] == a1 and [r[6] for r in b1[DSP1_N:]] == tt
    assert [init_list(nb, r) for r in b1[DSP1_N:]] == ti
    assert all(r[1] == 0 for r in b1[DSP1_N:]) and all(r[0] == r[5] == DSP1_N + k for k, r in enumerate(b1[DSP1_N:]))
    io = lambda r, k: [nb[r[k + 1] + j] for j in range(r[k])]
    assert [io(r, 9) for r in b1[DSP1_N:]][:-1] == [[0]] * (nt - 1) and io(b1[-1], 7) == [0]
    # one bus 8 writer per DSP, written after its source; ch 28 / 29 sent once each
    users = bus8_users(nb)
    assert users[DSP1][0] == [(DSP1_N + nt - 1,)], f"bus 8 writers {users}"
    assert users[DSP0][0] == [(144,)], f"bus 8 writers {users}"
    if MULTI:                                          # one drain per DSP, right before its writer
        assert users[DSP0][1] == [(143,)] and users[DSP1][1] == [(DSP1_N,)], f"bus 8 readers {users}"
    else:
        assert users[DSP0][1] == [] and users[DSP1][1] == [], f"bus 8 readers {users}"
    assert links(nb, DSP0, LINK_SEND, 28) == [22] and links(nb, DSP0, LINK_SEND, 29) == [142]
    assert links(nb, DSP0, LINK_SEND, 32) == [113]
    assert len(links(nb, DSP1, LINK_RECV, 29)) == len(links(b0, DSP1, LINK_RECV, 29)) + 1
    # the gate
    _, hg = header(nb, GATE)
    g = table(nb, GATE)
    assert hg[:3] == [1, 2, G_N]
    ty = [0, 0, MONO_R] + ([MONO_W] if MULTI else []) + [CORE, 0x80, 0]
    assert [r[6] for r in g] == ty and all(r[0] == r[5] == k for k, r in enumerate(g))
    assert init_list(nb, g[2]) == [1, BUS] and nb[g[2][10]] == 1 and g[2][7] == 0
    c = conns(nb, g[2])
    assert g[2][1] == 3 and c == [[2, c[0][1], 0]] and nb[c[0][1]: c[0][1] + 2] == [0, 0], "enable = root port 0"
    if MULTI:
        wb = g[G_WB]
        assert init_list(nb, wb) == [1, BUS] and wb[7] == 1 and nb[wb[8]] == 1 and wb[9] == 0
        cw = conns(nb, wb)
        assert wb[1] == 3 and cw == [[2, cw[0][1], 0]] and nb[cw[0][1]: cw[0][1] + 2] == [0, 0], "write-back enable"
        fs = table(b0, FXSEND)[8]
        assert wb[13:20] == fs[13:20] and wb[6] == fs[6]
    old = table(b0, GATE)
    sh = G_N - 5
    for k, r in ((0, g[0]), (1, g[1]), (2, g[2 + sh]), (3, g[3 + sh]), (4, g[4 + sh])):
        assert r[1:5] + r[6:] == old[k][1:5] + old[k][6:], f"gate member {k} changed"


# ---------------------------------------------------------------- the gate's model blob
def rebuild_model_blob(b):
    """Renumbered paths/tree, then the Key input and the root port 0 writer (hxtra blob_add_knobs' layout)."""
    b = list(b)
    assert b[0] == 3 and b[6] < b[10] < b[4] < b[8] and b[8] + 2 * b[9] == len(b), "unexpected blob layout"
    paths = t2.b2_paths(b)
    assert paths[13] == [4] and paths[15] == [3], "stock paths: Level [4], core [3]"
    b[14], b[16] = G_N - 1, G_N - 2                    # Level, core: stock [4], [3] -> build 3 [5], [4]; multi [6], [5]
    tl, cnt = b[2], b[3]
    tree = [b[tl + 4 * j: tl + 4 * j + 4] for j in range(cnt)]
    assert tree[0][:2] == [0, GATE] and [t[0] for t in tree[1:]] == [4, 3] and all(t[1] == 0xffffffff for t in tree[1:])
    b[tl + 4], b[tl + 8] = G_N - 1, G_N - 2

    po, pl, pin, npin, ini, nini, sub, nsub = b[6], b[7], b[10], b[11], b[4], b[5], b[8], b[9]
    pm = list(b[po: po + pl])
    assert pmenu.pmap_sizes(pm) == pm[12:18], "the map's sizes do not follow its tables"
    a, d, e = pm[0], pm[6], pm[8]
    nA, nC, nD, nE = pm[18], pm[20], pm[21], pm[22]
    nodes = [pm[a + 10 * k: a + 10 * k + 10] for k in range(nA)]
    ct = [pm[pm[4] + 4 * k: pm[4] + 4 * k + 4] for k in range(nC)]
    dt = [pm[d + 4 * k: d + 4 * k + 4] for k in range(nD)]
    et = [pm[e + 4 * k: e + 4 * k + 4] for k in range(nE)]
    assert sorted(r[2] for r in dt) == list(range(1, KEY_SLOT)), "slot map is not slots 1..5"
    pins = [b[pin + 4 * k: pin + 4 * k + 4] for k in range(npin)]
    root = {r[0] for r in pins if r[3] == 1 and b[r[0]: r[0] + 2] == [1, 0]}
    assert len(root) == 1
    root = root.pop()
    assert not [r for r in pins if r[0] == root and r[3] == 2], "the root already has port defaults"

    data = len(pm)
    pm += [root, 0, 0]                                 # writer data: root port 0 (as the Ring Mod's)
    key, wri = nA, nA + 1
    nodes.append([nodes[0][0], 0, key, INT_INPUT_OP, 1, 2, 0, 0, 1, 0])
    dt.append([key, nE, KEY_SLOT, 0])
    et.append([key, nE, nE, 0])
    nodes.append([data, 0, wri, WRITE_OP, 0, 3, 3, 3, 0, 0])
    ct.append([key, wri, 0, 0])
    pm[0] = len(pm)
    pm += [w for nd in nodes for w in nd]
    pm[4] = len(pm)
    pm += [w for r in ct for w in r]
    pm[6] = len(pm)
    pm += [w for r in dt for w in r]
    pm[8] = len(pm)
    pm += [w for r in et for w in r]
    pm[18], pm[20], pm[21], pm[22] = len(nodes), len(ct), len(dt), len(et)
    pm[12:18] = pmenu.pmap_sizes(pm)

    out = list(b[:po])
    new_po = len(out)
    out += pm
    new_pin = len(out)
    vals = new_pin + 4 * (npin + 2) + 2 * (nini + 3) + 2 * nsub
    for r in pins:
        out += r
    out += [root, KEY_SLOT, vals, 1]                   # Key = 0 (Self)
    out += [root, 0, vals + 2, 2]                      # root port 0 = off
    new_ini = len(out)
    for k in range(nini):
        t, off = b[ini + 2 * k: ini + 2 * k + 2]
        if po <= off < po + pl:
            off += new_po - po
        elif pin <= off < pin + 4 * npin:
            off += new_pin - pin
        else:
            assert off < po, f"relocation at {off:#x} is in no table this moves"
        out += [t, off]
    out += [1, new_po + data]
    out += [1, new_pin + 4 * npin, 1, new_pin + 4 * npin + 4]
    new_sub = len(out)
    assert all(w < po for w in b[sub: sub + 2 * nsub])
    out += b[sub: sub + 2 * nsub]
    assert len(out) == vals
    out += [1, 0, 1, 0]
    out[4], out[5], out[6], out[7] = new_ini, nini + 3, new_po, len(pm)
    out[8], out[10], out[11] = new_sub, new_pin, npin + 2
    return out


def evaluate_key(b, key):
    """Root port 0's value for Key = key, by the map: the writer of {root, 0, 0} and its single input."""
    pm = b[b[6]: b[6] + b[7]]
    nodes, edges = pmenu.tables(pm)
    root = next(r[0] for r in (b[b[10] + 4 * k: b[10] + 4 * k + 4] for k in range(b[11])) if r[3] == 2)
    w = [k for k, nd in enumerate(nodes) if nd[3] == WRITE_OP and list(pm[nd[0]: nd[0] + 3]) == [root, 0, 0]]
    assert len(w) == 1
    src = [f for f, t, _, _ in edges if t == w[0]]
    assert len(src) == 1 and nodes[src[0]][3] == INT_INPUT_OP
    dts = [pm[pm[6] + 4 * k: pm[6] + 4 * k + 4] for k in range(pm[21])]
    assert [r[2] for r in dts if r[0] == src[0]] == [KEY_SLOT]
    return key


def verify_model_blob(old, new, b0n):
    """Every stock writer still reaches the same member type; the knob defaults are stock plus Key."""
    po, pl = new[6], new[7]
    pm = new[po: po + pl]
    nodes, edges = pmenu.tables(pm)
    assert pmenu.pmap_sizes(pm) == pm[12:18]
    types = [m[6] for m in table(b0n, GATE)]
    po_o = old[6]
    pmo = old[po_o: po_o + old[7]]
    no, _ = pmenu.tables(pmo)
    wr_old = [tuple(pmo[n[0]: n[0] + 3]) for n in no if n[3] == WRITE_OP]
    wr_new = [tuple(pm[n[0]: n[0] + 3]) for n in nodes if n[3] == WRITE_OP]
    assert len(wr_new) == len(wr_old) + 1
    for (p, pid, f), (q, qid, g) in zip(wr_old, wr_new):
        assert (pid, f) == (qid, g)
        so = t2.b2_paths(old)[p]
        sn = t2.b2_paths(new)[q]
        if so != [0]:
            assert types[sn[0] - 1] == table_stock_types[so[0] - 1], f"writer {p} now hits another type"
    for key in (0, 1):
        assert evaluate_key(new, key) == key


table_stock_types = [0, 0, CORE, 0x80, 0]          # (stock member order)


# ---------------------------------------------------------------- Entry 4
def apply_e4(e4):
    e = bytearray(e4)
    h = list(struct.unpack_from('<10I', e, 0))
    db = pa.parse_entry3_full(bytes(e))
    m = pa.find_model(db, MODEL)
    assert m['name'] == MODEL
    w = list(m['words'])
    assert (w[6], w[7]) == (N_PAR, N_PAR), "the Hard Gate's parameters are not stock"
    assert [p['slot'] for p in m['params']] == list(range(1, N_PAR + 1))
    idx = {}
    for i, s in enumerate(db['strings']):
        idx.setdefault(s, i)
    for s in (KEY_NAME, KEY_NAME + "State", "displayType", "list", "0", "1"):
        assert s in idx, s
    # strings: "Self", "DI" appended to the section, in the gap before the next table
    so = h[3]
    nstr, slen = struct.unpack_from('<2I', e, so)
    recs = bytes(e[so + 8: so + 8 + 12 * nstr])
    data = bytes(e[so + 8 + 12 * nstr: so + slen])
    assert slen == h[5] and zlib.crc32(bytes(e[so: so + slen])) & 0xffffffff == h[4], "string section header"
    new = [s for s in KEY_LABELS if s not in idx]
    for s in new:
        raw = s.encode('latin1')
        recs += struct.pack('<3I', len(data), zlib.crc32(raw) & 0xffffffff, len(raw))
        data += raw + b'\x00'
        idx[s] = nstr
        nstr += 1
    section = struct.pack('<2I', nstr, 8 + len(recs) + len(data)) + recs + data
    nxt = min(x for x in (h[6], h[8]) + tuple(mm['words'][k] for mm in db['models'] for k in (1, 10, 11)) if x > so)
    assert so + len(section) <= nxt, "the strings do not fit before the next table"
    e[so: so + len(section)] = section
    h[5] = len(section)
    h[4] = zlib.crc32(section) & 0xffffffff
    # the parameter, its meta and state, past the end
    base = (len(e) + 3) & ~3
    e += bytes(base - len(e))
    tail = bytearray()
    meta = [("displayType", "list")] + [(str(k), s) for k, s in enumerate(KEY_LABELS)]
    meta_off = base
    tail += b''.join(struct.pack('<3I', idx[k], 7, idx[v]) for k, v in meta)
    st = [struct.unpack_from('<5I', e, w[10] + 20 * k) for k in range(N_PAR)]
    assert len({s[1] for s in st}) == 1 and [s[4] for s in st] == list(range(N_PAR))
    w[10] = base + len(tail)
    tail += bytes(e[m['words'][10]: m['words'][10] + 20 * N_PAR]) + struct.pack('<5I', 0, st[0][1], idx[KEY_NAME + "State"], 2, N_PAR)
    w[11] = base + len(tail)
    tail += bytes(e[m['words'][11]: m['words'][11] + 32 * N_PAR]) + \
        struct.pack('<5I3i', len(meta), meta_off, idx[KEY_NAME], 2, KEY_SLOT, 0, len(KEY_LABELS) - 1, 0)
    w[6], w[7] = N_PAR + 1, N_PAR + 1
    e += tail
    struct.pack_into('<14I', e, m['off'], *w)
    h[2] = len(e)
    struct.pack_into('<10I', e, 0, *h)
    return bytes(e), m['words'][2]


def verify_e4(old, new):
    a, b = pa.parse_entry3_full(old), pa.parse_entry3_full(new)
    assert len(a['models']) == len(b['models'])
    for ma, mb in zip(a['models'], b['models']):
        if ma['name'] != MODEL:
            assert repr(ma['params']) == repr(mb['params']) and ma['meta'] == mb['meta'], ma['name']   # (NaN-safe)
        else:
            assert [p['name'] for p in mb['params']] == [p['name'] for p in ma['params']] + [KEY_NAME]
            k = mb['params'][-1]
            assert k['slot'] == KEY_SLOT and k['type'] == 2 and k['meta'] == {'displayType': 'list', '0': 'Self', '1': 'DI'}
            assert [p['default'] for p in mb['params'][:-1]] == [p['default'] for p in ma['params']]
    assert b['strings'][:len(a['strings'])] == a['strings']


# ---------------------------------------------------------------- Entry 0
def apply_e0(e0, name_idx):
    im = smain.Image(e0)
    tab = im.u32(smain.TAB2_BASE_PTR)
    n = pa._decode_thumb_movw(im.rd(smain.TAB2_CNT_INSN, 4))[1]
    rows = [tab + 44 * i for i in range(n) if im.u32(tab + 44 * i) == name_idx]
    assert len(rows) == 1, f"{len(rows)} Table 2 rows for {MODEL}"
    cnt = struct.unpack('<3I', im.rd(rows[0] + 24, 12))
    assert cnt == (N_PAR,) * 3, f"Table 2 counts {cnt}"
    im.wr(rows[0] + 24, struct.pack('<3I', N_PAR + 1, N_PAR + 1, N_PAR + 1))
    return bytes(im.b), rows[0]


# ---------------------------------------------------------------- the stage
def model_blob_index(e4):
    return pa.find_model(pa.parse_entry3_full(e4), MODEL)['blob_index']


def apply(data):
    e4 = pa.get_entry_swapped(data, E_DB)
    e5 = pa.get_entry_swapped(data, E_GL)
    e0 = pa.get_entry_swapped(data, E_MAIN)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    dirs = t2.directory(w)
    l0, o0 = dirs[0]
    b0 = w[o0: o0 + l0]
    heap = [max(sums(b0, g)[i] for g in GRAPHS) for i in (0, 1)]
    nb0 = apply_b0(b0)
    verify_b0(b0, nb0, heap)
    out = pmenu.replace_blob(w, 0, nb0)
    k = model_blob_index(e4)
    lk, ok = t2.directory(out)[k]
    mb = out[ok: ok + lk]
    assert mb[0] == 3 and mb[mb[2] + 1] == GATE, f"blob {k} is not the Hard Gate Mono's"
    nmb = rebuild_model_blob(mb)
    l0n, o0n = t2.directory(out)[0]
    verify_model_blob(mb, nmb, out[o0n: o0n + l0n])
    out = pmenu.replace_blob(out, k, nmb)
    l0n, o0n = t2.directory(out)[0]
    assert out[o0n: o0n + l0n] == nb0 and out[t2.directory(out)[k][1]:][:len(nmb)] == nmb
    for j, (ln, off) in enumerate(t2.directory(w)):
        if j not in (0, k):
            lj, oj = t2.directory(out)[j]
            assert lj == ln and out[oj: oj + lj] == w[off: off + ln], f"blob {j} changed"
    new5 = struct.pack('<%dI' % len(out), *out)
    new4, name_idx = apply_e4(e4)
    verify_e4(e4, new4)
    new0, row = apply_e0(e0, name_idx)
    return new5, new4, new0, k, row


def main():
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")]
    data, _ = pa.load_l6ia_from_any(src)
    new5, new4, new0, k, row = apply(data)
    img, _, _ = l6ia.rebuild_archive(data, {E_GL: new5, E_DB: new4, E_MAIN: new0})
    assert pa.get_entry_swapped(img, E_COPY) == pa.get_entry_swapped(data, E_COPY), "Entry 1 changed"
    open(dst, "wb").write(img)
    if not MULTI:
        print(f"gate-key{'4 (multi)' if MULTI else '3'}: DSP0 members 22/112/113/143/144 (mic -> ch 28 direct, raw mic -> ch 32 from 113, "
              f"guitar -> mono bus {BUS} at 144, no system reader; DM -1); "
              f"DSP1 +2 members (ch 29 -> mono bus {BUS})")
    if MULTI:
        print(f"gate-key4: drains: DSP0 member 143 = bus {BUS} read before writer 144; DSP1 {DSP1_N} drain, "
              f"{DSP1_N + 1} receive ch 29, {DSP1_N + 2} write; {MODEL} member 3 writes the key back to bus {BUS}")
    print(f"gate-key3: {MODEL} member 2 = mono bus {BUS} read, enabled by root port 0; model blob {k} renumbered, "
          f"Key (slot {KEY_SLOT}) -> root port 0")
    print(f"gate-key3: Entry 4 Key parameter (Self / DI); Entry 0 Table 2 row {row:#x}: 5 -> 6 parameters")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
