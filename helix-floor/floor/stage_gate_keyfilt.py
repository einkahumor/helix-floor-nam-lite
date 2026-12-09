#!/usr/bin/env python3
"""Build 11 (docs/GATE_KEY_TEST11.md; builds 7..9 and tests 10C..10F failed on the unit): Key Low Cut / Key High Cut
on Hard Gate Mono. The cause of those failures: the map's member table (word 10, word 23 entries of 8 words)
stayed where build 3 left it, with room for 2 entries, and ran into map data; see member_table().

Runs after stage_bus_peek.py (build 6). Two stock biquads (primitive 0x102, copies of the EQ
"Low Cut/High Cut" block's members) filter the gate's key buffer after the DI Peek:
  Blob 0     the gate composite 6 -> 8 members: 3 high-pass, 4 low-pass (buffer 1 -> 1); core, Level and
             output move to 5, 6, 7
  blob 11    the gate's model blob, rewritten in the stock layout (model_blob.py): the tree's core and
             Level slots 4, 5 -> 6, 7 and the filters' 4, 5; init records type 4 / 3, 19.9 / 20100 Hz,
             gain 0, Q 0.707; inputs on slots 7, 8 each writing its filter's pid 2; root defaults
  Entry 4    parameters KeyLowCut, KeyHighCut (slots 7, 8), the EQ block's LowCut / HighCut ranges
  Entry 0    the gate's Table 2 counts 6 -> 8; its Table 1 DSP cost 115 -> 170

usage: stage_gate_keyfilt.py <in.l6ia> <out.l6ia>
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
import model_blob as mb  # noqa: E402
import stage_main as smain  # noqa: E402
import stage_phones_ret34b as t2  # noqa: E402
import stage_phones_menu as pmenu  # noqa: E402
from stage_model import BLOB0_CAP  # noqa: E402
from stage_gate_key2 import table, header, conns, init_list, evaluate_key, GATE, CORE  # noqa: E402
from stage_bus_peek import PEEK  # noqa: E402

E_MAIN, E_COPY, E_DB, E_GL = 0, 1, 4, 5
MODEL, DONOR = "HD2_GateHardGateMono", "HD2_EQLowCutHighCutMono"
EQ = 0x6000d2                               # the donor's composite; member 2 a stock biquad
BIQUAD = 0x102
N_OLD, N_NEW = 6, 8                         # gate members, build 6 -> 7
SLOT_MOVE = {4: 6, 5: 7, 6: 8}              # tree slot / path = member + 1: core, Level, output
HP_SLOT, LP_SLOT = 4, 5                     # the new members 3, 4
N_PAR = 6                                   # gate parameters after build 3
LC_SLOT, HC_SLOT = 7, 8
F = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
FILTERS = ((HP_SLOT, 4, 19.9, LC_SLOT), (LP_SLOT, 3, 20100.0, HC_SLOT))   # slot, type, freq, knob slot
Q = 0.707
COST_OLD, COST_NEW = 115, 170
KNOBS = (("KeyLowCut", "LowCut", LC_SLOT),          # shown with the donor's own names: "Low Cut",
         ("KeyHighCut", "HighCut", HC_SLOT))        # "High Cut" (short "Hi Cut")
WRITE_OP, FLOAT_INPUT_OP, READ_OP = 1, 10, 2


def member_table(pm, n):
    """Map word 23 = n and a fresh member table (word 10, n x 8 zero words) at the map's end, right after the E
    table as in every stock blob. The DSP's map setup (VISA 0x17a95b) walks word 23 entries of 8 words from word
    10 and sets up any entry whose first word is not 0 as a nested map. Build 3 left the gate's table at word 241,
    room for 2 entries, with its Key writer's data at 257: builds 7..10F (4 entries) ran into it and the map died."""
    old, k = pm[10], pm[23]
    assert all(v == 0 for v in pm[old: old + 8 * k]), "the old member table is not empty"
    pm[23] = n
    pm[10] = len(pm)
    pm += [0] * (8 * n)


# ---------------------------------------------------------------- Blob 0
def apply_b0(b0, own_init=False):
    """own_init (test 10B): each filter carries its pids as a Blob 0 init list {1 type, 2 Hz, 3 gain, 4 Q},
    as 1649 stock biquads do, instead of model-blob init records."""
    g = table(b0, GATE)
    assert [r[6] for r in g] == [0, 0, PEEK, CORE, 0x80, 0], f"the gate is not build 6's: {[hex(r[6]) for r in g]}"
    assert all(r[0] == r[5] == k for k, r in enumerate(g))
    key_list = g[1][10]
    assert b0[key_list] == 1 and g[1][9] == 1, "the tap's output list is not [1]"
    eq = table(b0, EQ)
    tmpl = eq[2]
    assert tmpl[6] == BIQUAD and tmpl[13:16] == [9, 4, 0] and tmpl[11] == 0 and tmpl[4] == 0
    assert tmpl[7] == 1 and tmpl[9] == 1
    nb = list(b0)
    new = []
    for k in (3, 4):
        r = list(tmpl)
        r[0] = r[5] = k
        r[1], r[2] = 0, g[1][2]                      # no enable (the donor's root-port enables stay there)
        r[8], r[10] = key_list, key_list             # buffer 1 -> buffer 1
        r[12] = g[1][12]                             # empty init list (the model blob sets the pids)
        new.append(r)
    if own_init:
        for r, (s, typ, hz, knob) in zip(new, FILTERS):
            r[11], r[12] = 4, len(nb)
            nb += [1, typ, 2, F(hz), 3, 0, 4, F(Q)]
    moved = []
    for k, r in enumerate(g[3:]):
        r = list(r)
        r[0] = r[5] = 5 + k
        moved.append(r)
    tg = len(nb)
    nb += [w for r in g[:3] + new + moved for w in r]
    og, _ = header(nb, GATE)
    nb[og + 2], nb[og + 3] = N_NEW, tg
    return nb, tmpl


def verify_b0(b0, nb, tmpl, own_init=False):
    pa.sharc_blob0_check(nb, max_words=BLOB0_CAP)
    og = header(b0, GATE)[0]
    assert [i for i in range(len(b0)) if nb[i] != b0[i]] == [og + 2, og + 3], "Blob 0 changed outside the gate's header"
    old, g = table(b0, GATE), table(nb, GATE)
    assert [r[6] for r in g] == [0, 0, PEEK, BIQUAD, BIQUAD, CORE, 0x80, 0]
    assert all(r[0] == r[5] == k for k, r in enumerate(g))
    assert g[:3] == old[:3]
    for k in (3, 4):
        r = g[k]
        assert r[1] == 0 and r[13:] == tmpl[13:] and r[6:8] == tmpl[6:8] and r[9] == tmpl[9]
        s, typ, hz, knob = FILTERS[k - 3]
        assert init_list(nb, r) == ([1, typ, 2, F(hz), 3, 0, 4, F(Q)] if own_init else []), f"member {k} init list"
        assert [nb[r[8]]] == [nb[r[10]]] == [1]
    for k in range(3):
        a, b = old[3 + k], g[5 + k]
        assert a[1:5] + a[6:] == b[1:5] + b[6:], f"member {3 + k} changed"
    io = lambda r, k: [nb[r[k + 1] + j] for j in range(r[k])]
    assert io(g[5], 7) == [0, 1] and io(g[5], 9) == [0], "the core still takes [audio, key]"


# ---------------------------------------------------------------- the model blob
def remap_path(x, ref):
    v = x.value(ref)
    assert len(v) == 1
    return x.array([SLOT_MOVE.get(v[0], v[0])])


def apply_blob_move(words):
    """Test 10B: only the renumbering that the member move needs (core 4 -> 6, Level 5 -> 7 in tree slots,
    init records, writers, the op 2 node, the sub list). No new tree/sub entries, init records or knobs."""
    x = mb.Blob.load(words)
    assert x.tree[0][:2] == [0, GATE] and sorted(t[0] for t in x.tree[1:]) == [4, 5]
    for t in x.tree[1:]:
        t[0] = SLOT_MOVE[t[0]]
    pm = x.pm
    nodes, _ = pmenu.tables(pm)
    writers = [k for k, nd in enumerate(nodes) if nd[3] == WRITE_OP]
    readers = [k for k, nd in enumerate(nodes) if nd[3] == READ_OP]
    assert len(readers) == 1 and x.value(pm[nodes[readers[0]][0] + 1]) == [4], "the op 2 node does not read the core"
    assert sorted(x.map_refs) == sorted([nodes[k][0] for k in writers] + [nodes[readers[0]][0] + 1])
    for k in x.map_refs:
        pm[k] = remap_path(x, pm[k])
    for r in x.pins:
        r[0] = remap_path(x, r[0])
    for s in x.sub:
        s[0] = remap_path(x, s[0])
    return x.dump()


def verify_blob_move(old_words, new_words, gate_types):
    old, new = mb.Blob.load(old_words), mb.Blob.load(new_words)
    assert new.dump() == new_words and not mb.stock_rules(new), mb.stock_rules(new)
    for key in (0, 1):
        assert evaluate_key(new_words, key) == key
    so, sn = mb.semantic(old), mb.semantic(new)
    mv = lambda v: tuple(SLOT_MOVE.get(c, c) for c in v) if len(v) == 1 else v
    # everything equal once old paths are moved: tree slots, pins, sub paths, the map's path refs
    tree = [(SLOT_MOVE.get(t[0], t[0]) if i else t[0],) + tuple(t[1:]) for i, t in enumerate(so[2])]
    assert sn[2] == tree, "tree"
    pm_old = [("ref", mv(w[1])) if isinstance(w, tuple) else w for w in so[3]]
    assert sn[3] == pm_old, "map"
    assert sn[5] == [(mv(p), pid, v, k) for p, pid, v, k in so[5]], "init records"
    assert sn[7] == [(mv(a), b) for a, b in so[7]], "sub list"
    assert (sn[0], sn[1], sn[4], sn[6]) == (so[0], so[1], so[4], so[6])
    for t in new.tree[1:]:
        assert gate_types[t[0] - 1] in (CORE, 0x80), "a tree slot is not the core or Level"


def apply_blob(words, knob_map=True, filter_pins=True):
    """knob_map=False (test 10D): the filters' tree, sub-list and init records only; no root defaults 7, 8,
    no map inputs or writers, map word 23 unchanged."""
    x = mb.Blob.load(words)
    old = mb.Blob.load(words)
    # tree: root, then Level (5) and core (4) as build 3 left them
    assert x.tree[0][:2] == [0, GATE] and x.tree[0][3] == len(x.tree) - 1
    assert sorted(t[0] for t in x.tree[1:]) == [4, 5] and all(t[1] == 0xffffffff and t[3] == 0 for t in x.tree[1:])
    for t in x.tree[1:]:
        t[0] = SLOT_MOVE[t[0]]
    for s, *_ in FILTERS:
        x.tree.append([s, 0xffffffff, 0, 0])
    x.tree[0][3] = len(x.tree) - 1
    # paths: every path ref (init records, writers, the sub list's first words)
    pm = x.pm
    nodes, edges = pmenu.tables(pm)
    writers = [k for k, nd in enumerate(nodes) if nd[3] == WRITE_OP]
    readers = [k for k, nd in enumerate(nodes) if nd[3] == READ_OP]     # op 2: {1, path, ...}, the core's
    assert len(readers) == 1 and x.value(pm[nodes[readers[0]][0] + 1]) == [4], "the op 2 node does not read the core"
    assert sorted(x.map_refs) == sorted([nodes[k][0] for k in writers] + [nodes[readers[0]][0] + 1]), \
        "a map ref that is neither a writer's path nor the op 2 node's"
    for k in x.map_refs:
        pm[k] = remap_path(x, pm[k])
    for r in x.pins:
        r[0] = remap_path(x, r[0])
    for s in x.sub:
        s[0] = remap_path(x, s[0])
    # init records: the filters' pids, the knobs' root defaults
    root = x.array([0])
    new_pins = []
    for s, typ, hz, knob in FILTERS:
        if not filter_pins:                          # test 10F: Blob 0 init lists set the filters (as 10B)
            continue
        p = x.array([s])
        new_pins += [[p, 1, x.value_array([typ]), 1], [p, 2, x.value_array([F(hz)]), 1],
                     [p, 3, x.value_array([0]), 1], [p, 4, x.value_array([F(Q)]), 1]]
    for s, typ, hz, knob in FILTERS:
        if knob_map:
            new_pins.append([root, knob, x.value_array([F(hz)]), 1])
    for r in new_pins:
        x.reloc_order.append(("p", len(x.pins)))
        x.pins.append(r)
    # sub list: the filters, numbered after the others
    ords = sorted(x.value(s[1])[0] for s in x.sub)
    assert ords == list(range(1, len(x.sub) + 1)), f"sub list ordinals {ords}"
    for s, *_ in FILTERS:
        x.sub.append([x.array([s]), x.array([len(x.sub) + 1])])
    if not knob_map:
        assert pm[23] == len(old.sub) == 2
        assert pm[8] + 4 * pm[22] == len(pm), "the E table is not the map's end"
        member_table(pm, len(x.sub))                 # word 23 = 4 (10E) and the table moved (build 11)
        out = x.dump()
        return out, old, new_pins
    # the map: two float inputs (slots 7, 8), each with one writer to its filter's pid 2
    assert pmenu.pmap_sizes(pm) == pm[12:18], "the map's sizes do not follow its tables"
    a, d, e = pm[0], pm[6], pm[8]
    nA, nC, nD, nE = pm[18], pm[20], pm[21], pm[22]
    nodes = [pm[a + 10 * k: a + 10 * k + 10] for k in range(nA)]
    ct = [pm[pm[4] + 4 * k: pm[4] + 4 * k + 4] for k in range(nC)]
    dt = [pm[d + 4 * k: d + 4 * k + 4] for k in range(nD)]
    et = [pm[e + 4 * k: e + 4 * k + 4] for k in range(nE)]
    assert sorted(r[2] for r in dt) == list(range(1, N_PAR + 1)), "slot map is not slots 1..6"
    fin = next(nd for nd in nodes if nd[3] == FLOAT_INPUT_OP)
    wtp = next(nd for k, nd in enumerate(nodes) if nd[3] == WRITE_OP and pm[nd[0] + 2] == 1)
    for s, typ, hz, knob in FILTERS:
        data = len(pm)
        pm += [x.array([s]), 2, 1]                   # writer data: {path, pid 2, 1} (as the donor's)
        x.map_refs.append(data)
        x.reloc_order.append(("m", data))
        i, wi = len(nodes), len(nodes) + 1
        nodes.append([fin[0], 0, i] + list(fin[3:]))
        dt.append([i, len(et), knob, 0])
        et.append([i, len(et), len(et), 0])
        nodes.append([data, 0, wi] + list(wtp[3:]))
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
    assert pm[23] == len(old.sub) == 2, "map word 23 is not the gate's sub-list count"
    assert pm[8] + 4 * pm[22] == len(pm)
    member_table(pm, len(x.sub))                     # word 23 = 4, its table moved to the end (build 11)
    pm[12:18] = pmenu.pmap_sizes(pm)
    out = x.dump()
    return out, old, new_pins


def verify_blob(old_words, new_words, gate_types, knob_map=True, filter_pins=True):
    old, new = mb.Blob.load(old_words), mb.Blob.load(new_words)
    assert new.dump() == new_words, "the new blob does not round-trip"
    assert not mb.stock_rules(new), f"the gate blob breaks the stock array rules: {mb.stock_rules(new)}"
    for key in (0, 1):
        assert evaluate_key(new_words, key) == key
    v = lambda x, r: x.value(r)
    # writers: the old ones reach the same member types at the same pids; the two new ones the biquads' pid 2
    def wr(x):
        nodes, edges = pmenu.tables(x.pm)
        out = []
        for k, nd in enumerate(nodes):
            if nd[3] == WRITE_OP:
                slot = v(x, x.pm[nd[0]])[0]
                src = [f for f, t, _, _ in edges if t == k]
                out.append((slot, x.pm[nd[0] + 1], x.pm[nd[0] + 2], [nodes[s][3] for s in src]))
        return out
    wo, wn = wr(old), wr(new)
    old_types = [0, 0, PEEK, CORE, 0x80, 0]
    assert len(wn) == len(wo) + (2 if knob_map else 0)
    for (so, pid, f, src), (sn, qid, g, srn) in zip(wo, wn):
        assert (pid, f, src) == (qid, g, srn) and sn == SLOT_MOVE.get(so, so)
        if so:
            assert gate_types[sn - 1] == old_types[so - 1]
    for (s, pid, f, src), (fs, *_) in zip(wn[len(wo):], FILTERS):
        assert (s, pid, f, src) == (fs, 2, 1, [FLOAT_INPUT_OP]) and gate_types[s - 1] == BIQUAD
    def rd(x):
        nodes, _ = pmenu.tables(x.pm)
        return [(x.pm[nd[0]], v(x, x.pm[nd[0] + 1]), x.pm[nd[0] + 2: nd[0] + 4]) for nd in nodes if nd[3] == READ_OP]
    (a0, po_, ao), = rd(old)
    (a1, pn_, an), = rd(new)
    assert (a0, ao) == (a1, an) and po_ == [4] and pn_ == [6] and gate_types[5] == CORE, "the op 2 node lost the core"
    # init records: the old ones, moved; then the additions
    pins = lambda x: [(v(x, r[0]), r[1], v(x, r[2]), r[3]) for r in x.pins]
    po, pn = pins(old), pins(new)
    assert pn[:len(po)] == [([SLOT_MOVE.get(p[0], p[0])], pid, val, k) for p, pid, val, k in po]
    want = []
    for s, typ, hz, knob in FILTERS:
        if filter_pins:
            want += [([s], 1, [typ], 1), ([s], 2, [F(hz)], 1), ([s], 3, [0], 1), ([s], 4, [F(Q)], 1)]
    if knob_map:
        want += [([0], knob, [F(hz)], 1) for s, typ, hz, knob in FILTERS]
    assert pn[len(po):] == want
    assert sorted(t[0] for t in new.tree[1:]) == [4, 5, 6, 7]
    assert [(new.value(a), new.value(b)) for a, b in new.sub[2:]] == [([s], [3 + j]) for j, (s, *_) in enumerate(FILTERS)]
    pm = new.pm
    D = [pm[pm[6] + 4 * k: pm[6] + 4 * k + 4] for k in range(pm[21])]
    assert sorted(r[2] for r in D) == list(range(1, N_PAR + (3 if knob_map else 1)))
    assert pm[10] == pm[8] + 4 * pm[22] and len(pm) == pm[10] + 8 * pm[23] and pm[23] == len(new.sub) \
        and not any(pm[pm[10]:]), "the member table is not an empty table of 8 x word 23 after the E table"
    if not knob_map:
        assert pm[:len(old.pm)] == [old.pm[i] if i not in old.map_refs and i not in (10, 23) else pm[i]
                                    for i in range(len(old.pm))] \
            and pm[23] == len(new.sub) == 4 and pm[10] == len(old.pm) and pm[len(old.pm):] == [0] * 32, \
            "the map changed beyond its path refs"
        assert [new.value(pm[i]) for i in old.map_refs] == [[SLOT_MOVE.get(old.value(old.pm[i])[0], old.value(old.pm[i])[0])]
                                                            for i in old.map_refs]
    assert sorted(new.map_refs) == sorted(set(new.map_refs))
    assert all(m in new.reloc_order for m in [("m", k) for k in new.map_refs])
    assert sorted(k for t, k in new.reloc_order if t == "p") == list(range(len(new.pins)))


# ---------------------------------------------------------------- Entry 4 (the model database)
def apply_e4(e4):
    e = bytearray(e4)
    h = list(struct.unpack_from('<10I', e, 0))
    db = pa.parse_entry3_full(bytes(e))
    m, dn = pa.find_model(db, MODEL), pa.find_model(db, DONOR)
    w = list(m['words'])
    assert (w[6], w[7]) == (N_PAR, N_PAR) and [p['slot'] for p in m['params']] == list(range(1, N_PAR + 1))
    assert m['params'][-1]['name'] == "Key"
    donor = {p['name']: k for k, p in enumerate(dn['params'])}
    idx = {}
    for i, s in enumerate(db['strings']):
        idx.setdefault(s, i)
    wanted = []
    for name, src, slot in KNOBS:
        wanted += [name, name + "State"]
    so = h[3]
    nstr, slen = struct.unpack_from('<2I', e, so)
    recs = bytes(e[so + 8: so + 8 + 12 * nstr])
    data = bytes(e[so + 8 + 12 * nstr: so + slen])
    assert slen == h[5] and zlib.crc32(bytes(e[so: so + slen])) & 0xffffffff == h[4], "string section header"
    for s in wanted:
        assert s not in idx, f"string {s!r} exists already"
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
    prec, srec = [], []
    st = [struct.unpack_from('<5I', e, w[10] + 20 * k) for k in range(N_PAR)]
    assert [s[4] for s in st] == list(range(N_PAR))
    for j, (name, src, slot) in enumerate(KNOBS):
        k = donor[src]
        dr = struct.unpack_from('<5I3I', e, dn['words'][11] + 32 * k)
        dmeta = [struct.unpack_from('<3I', e, dr[1] + 12 * i) for i in range(dr[0])]
        ds = struct.unpack_from('<5I', e, dn['words'][10] + 20 * k)
        meta = list(dmeta)                           # the donor's display: "Low Cut" / "High Cut", Hz, Off
        assert all(t == 7 for _, t, _ in meta)
        moff = base + len(tail)
        tail += b''.join(struct.pack('<3I', *r) for r in meta)
        prec.append(struct.pack('<5I3I', len(meta), moff, idx[name], dr[3], slot, dr[5], dr[6], dr[7]))
        srec.append(struct.pack('<5I', ds[0], ds[1], idx[name + "State"], ds[3], N_PAR + j))
    w[10] = base + len(tail)
    tail += bytes(e[m['words'][10]: m['words'][10] + 20 * N_PAR]) + b''.join(srec)
    w[11] = base + len(tail)
    tail += bytes(e[m['words'][11]: m['words'][11] + 32 * N_PAR]) + b''.join(prec)
    w[6], w[7] = N_PAR + 2, N_PAR + 2
    e += tail
    struct.pack_into('<14I', e, m['off'], *w)
    h[2] = len(e)
    struct.pack_into('<10I', e, 0, *h)
    return bytes(e), m['words'][2]


def verify_e4(old, new):
    a, b = pa.parse_entry3_full(old), pa.parse_entry3_full(new)
    assert len(a['models']) == len(b['models'])
    da = {p['name']: p for p in pa.find_model(a, DONOR)['params']}
    for ma, mbm in zip(a['models'], b['models']):
        if ma['name'] != MODEL:
            assert repr(ma['params']) == repr(mbm['params']) and ma['meta'] == mbm['meta'], ma['name']
            continue
        nooff = lambda ps: repr([{k: v for k, v in p.items() if k != 'off'} for p in ps])
        assert nooff(mbm['params'][:N_PAR]) == nooff(ma['params'])
        for p, (name, src, slot) in zip(mbm['params'][N_PAR:], KNOBS):
            d = da[src]
            assert p['name'] == name and p['slot'] == slot
            assert (p['type'], p['min'], p['max'], p['default']) == (d['type'], d['min'], d['max'], d['default'])
            assert p['meta'] == d['meta'], p['meta']
    assert b['strings'][:len(a['strings'])] == a['strings']


# ---------------------------------------------------------------- Entry 0
def apply_e0(e0, name_idx):
    im = smain.Image(e0)
    tab = im.u32(smain.TAB2_BASE_PTR)
    n = pa._decode_thumb_movw(im.rd(smain.TAB2_CNT_INSN, 4))[1]
    rows = [tab + 44 * i for i in range(n) if im.u32(tab + 44 * i) == name_idx]
    assert len(rows) == 1
    assert struct.unpack('<3I', im.rd(rows[0] + 24, 12)) == (N_PAR,) * 3
    im.wr(rows[0] + 24, struct.pack('<3I', *(N_PAR + 2,) * 3))
    t1 = im.u32(smain.TAB1_BASE_PTRS[0])
    n1 = pa._decode_thumb_movw(im.rd(smain.TAB1_CNT_INSN, 4))[1]
    r1 = [t1 + 12 * i for i in range(n1) if im.u32(t1 + 12 * i) == name_idx]
    assert len(r1) == 1 and im.u32(r1[0] + 8) == COST_OLD, "the gate's DSP cost is not stock"
    im.wr(r1[0] + 8, struct.pack('<I', COST_NEW))
    new = bytes(im.b)
    diff = [i for i in range(len(e0)) if e0[i] != new[i]]
    assert len(diff) <= 12 + 4
    return new, rows[0], r1[0]


# ---------------------------------------------------------------- the stage
def main():
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")]
    data, _ = pa.load_l6ia_from_any(src)
    e4 = pa.get_entry_swapped(data, E_DB)
    e5 = pa.get_entry_swapped(data, E_GL)
    e0 = pa.get_entry_swapped(data, E_MAIN)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    l0, o0 = t2.directory(w)[0]
    b0 = w[o0: o0 + l0]
    move_only = "--move-only" in sys.argv          # test 10B (docs/GATE_KEY_TEST10B.md)
    tree_only = "--tree-only" in sys.argv          # test 10F (docs/GATE_KEY_TEST10F.md): 10B + the filters' tree/sub entries
    nb0, tmpl = apply_b0(b0, own_init=move_only or tree_only)
    verify_b0(b0, nb0, tmpl, own_init=move_only or tree_only)
    out = pmenu.replace_blob(w, 0, nb0)
    k = pa.find_model(pa.parse_entry3_full(e4), MODEL)['blob_index']
    lk, ok = t2.directory(out)[k]
    blob = out[ok: ok + lk]
    assert blob[blob[2] + 1] == GATE, f"blob {k} is not the Hard Gate Mono's"
    if move_only:
        nblob = apply_blob_move(blob)
        verify_blob_move(blob, nblob, [r[6] for r in table(nb0, GATE)])
    else:
        knob_map = "--no-map" not in sys.argv and not tree_only      # test 10E (docs/GATE_KEY_TEST10E.md; 10D had word 23 = 2)
        nblob, _, _ = apply_blob(blob, knob_map, filter_pins=not tree_only)
        verify_blob(blob, nblob, [r[6] for r in table(nb0, GATE)], knob_map, filter_pins=not tree_only)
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
    blob_only = "--blob-only" in sys.argv or "--no-map" in sys.argv or tree_only   # tests 10C, 10D: Entries 0 and 4 as build 6
    if move_only or blob_only:                      # no knobs: Entries 0 and 4 stay as build 6
        img, _, _ = l6ia.rebuild_archive(data, {E_GL: new5})
        assert pa.get_entry_swapped(img, E_DB) == e4 and pa.get_entry_swapped(img, E_MAIN) == e0
    else:
        new4, name_idx = apply_e4(e4)
        verify_e4(e4, new4)
        new0, row2, row1 = apply_e0(e0, name_idx)
        img, _, _ = l6ia.rebuild_archive(data, {E_GL: new5, E_DB: new4, E_MAIN: new0})
    assert pa.get_entry_swapped(img, E_COPY) == pa.get_entry_swapped(data, E_COPY), "Entry 1 changed"
    for j in range(2, 16):
        if j in (E_DB, E_GL):
            continue
        try:
            assert pa.get_entry_swapped(img, j) == pa.get_entry_swapped(data, j), f"Entry {j} changed"
        except IndexError:
            break
    open(dst, "wb").write(img)
    if move_only:
        print(f"key-filters --move-only: {MODEL} members 3, 4 biquads at Off with Blob 0 init lists; core/Level/output "
              f"-> 5/6/7; blob {k} renumbered only ({lk} -> {len(nblob)} words); Entries 0, 4 unchanged")
        print(f"wrote {dst}")
        return
    if blob_only:
        if tree_only:
            print(f"key-filters --tree-only: 10B's graph (filters set by Blob 0 init lists); blob {k} + the filters' tree and "
                  f"sub-list entries, map word 23 = 4; no init records, no knob map ({lk} -> {len(nblob)} words); "
                  f"Entries 0, 4 unchanged")
            print(f"wrote {dst}")
            return
        if "--no-map" in sys.argv:
            print(f"key-filters --no-map: build 9's graph; blob {k} with the filters' tree, sub-list and init records, "
                  f"map word 23 = 4, no knob map, no root defaults ({lk} -> {len(nblob)} words); Entries 0, 4 unchanged")
            print(f"wrote {dst}")
            return
        print(f"key-filters --blob-only: build 11's graph and blob {k} ({lk} -> {len(nblob)} words); Entries 0, 4 unchanged "
              f"(no knobs on the unit, cost {COST_OLD})")
        print(f"wrote {dst}")
        return
    print(f"key-filters: {MODEL} members 3 high-pass, 4 low-pass ({BIQUAD:#x}, buffer 1 -> 1); core/Level/output -> 5/6/7")
    print(f"key-filters: blob {k} {lk} -> {len(nblob)} words (stock layout), init type 4 19.9 Hz / type 3 20100 Hz, Q {Q}; "
          f"knobs on slots {LC_SLOT}, {HC_SLOT} -> pid 2")
    print(f"key-filters: Entry 4 KeyLowCut / KeyHighCut; Entry 0 Table 2 row {row2:#x} {N_PAR} -> {N_PAR + 2}, "
          f"Table 1 row {row1:#x} cost {COST_OLD} -> {COST_NEW}")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
