#!/usr/bin/env python3
"""TEST build stage 2: FX Return 3/4 always added to the headphones, nothing taken away
(docs/PHONES_RET34_TEST2.md; replaces stage_phones_ret34.py, which overwrote USB In 1/2).

DSP1's system graph, composite 0x600001 (Blob 0), gets a new member table:

  0..196    stock 0..196 (unchanged)
  197, 198  LinkPort_Receive ch 26 -> b4, ch 27 -> b5   (fillers: same as 199/200)
  199, 200  LinkPort_Receive ch 26 (Return 3) -> b4, ch 27 (Return 4) -> b5
  201       stereo bus write b4/b5 -> bus 10 (headphones), no enable binding
  202..237  stock 202..237 (unchanged)
  238..242  stock 197..201, the headphone group (read bus 10, gains, Headphone_Out), moved

The table is appended to Blob 0 and the composite header repointed; nothing already in Blob 0
moves. The two moved members anything refers to (198, 199: the headphone gains) are renumbered
in blob 2 (HD2_AppDSP1): paths 57/59 and the root's node-tree children 41/42. Every value used
is checked against stock first.

usage: stage_phones_ret34b.py <in.l6ia> <out.l6ia>
"""
import struct
import sys

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
from stage_model import BLOB0_CAP  # noqa: E402
from stage_slots import sums, GRAPHS  # noqa: E402

COMP = 0x600001
BLOB_DSP1 = 2                                     # HD2_AppDSP1's model blob
STOCK_HDR = (48, 9, 238, 0x1fed, 2, 14297, 0)     # n_in, n_out, n_members, members_off, ...
N_OLD, N_NEW = 238, 243
MOVE_FROM, MOVE_TO = 197, 238                     # stock 197..201 -> 238..242

STOCK = {
    58:  [0x3a, 0, 0x33b3, 0, 0, 0x3a, 0x232b, 0, 0x33b0, 1, 0x33b0, 1, 0x33b1, 1, 0, 0, 0, 0, 0, 0],
    59:  [0x3b, 0, 0x33b6, 0, 0, 0x3b, 0x232b, 0, 0x33b3, 1, 0x33b3, 1, 0x33b4, 1, 0, 0, 0, 0, 0, 0],
    177: [0xb1, 3, 0x36c6, 0, 0, 0xb1, 0x25e8, 2, 0x36c2, 0, 0x36c4, 1, 0x36c4, 1, 0, 0, 0, 0, 0, 0],
    197: [0xc5, 0, 0x374d, 0, 0, 0xc5, 0x261a, 0, 0x3749, 2, 0x3749, 1, 0x374b, 1, 0, 0, 0, 0, 0, 0],
    198: [0xc6, 3, 0x3753, 0, 0, 0xc6, 0x80, 1, 0x374d, 1, 0x374e, 2, 0x374f, 2, 1, 0, 0, 0, 0, 0],
    199: [0xc7, 3, 0x375e, 0, 0, 0xc7, 0x80, 1, 0x3758, 1, 0x3759, 2, 0x375a, 2, 1, 0, 0, 0, 0, 0],
    200: [0xc8, 0, 0x3766, 0, 0, 0xc8, 0x2aab, 1, 0x3763, 0, 0x3764, 1, 0x3764, 1, 0, 0, 0, 0, 0, 0],
    201: [0xc9, 0, 0x3769, 0, 0, 0xc9, 0x2aab, 1, 0x3766, 0, 0x3767, 1, 0x3767, 1, 0, 0, 0, 0, 0, 0],
}
LISTS = {
    0x3769: [4],          # buffer 4 (member 201's in list)
    0x3766: [5],          # buffer 5 (member 200's in list)
    0x33b1: [1, 26],      # param 1 = link channel 26 (FX Return 3)
    0x33b4: [1, 27],      # param 1 = link channel 27 (FX Return 4)
    0x36c2: [4, 5],       # buffers 4, 5
    0x36c4: [1, 10],      # param 1 = bus 10 (the headphone bus)
}
# blob 2 words naming a moved member (1-based): word -> (stock, new)
B2_REFS = {58: (199, 240), 60: (200, 241), 3026: (199, 240), 3022: (200, 241)}
B2_LEN, B2_TREE, B2_ROOT = 0x71be, 0xb26, (0, COMP, 0xb2a, 90)


def rec(base, idx, **set_):
    r = list(STOCK[base])
    r[0] = r[5] = idx
    for k, v in set_.items():
        r[int(k[1:])] = v
    return r


def new_records():
    """Records for positions 197..201 and 238..242."""
    rx26 = lambda i: rec(58, i, w10=0x3769)            # out [4], init (1, 26)
    rx27 = lambda i: rec(59, i, w10=0x3766)            # out [5], init (1, 27)
    out = {197: rx26(197), 198: rx27(198), 199: rx26(199), 200: rx27(200),
           201: rec(177, 201, w1=0)}                   # in [4, 5], init (1, 10), no connection record
    for k in range(5):
        out[MOVE_TO + k] = rec(MOVE_FROM + k, MOVE_TO + k)
    return out


def directory(w):
    d, nb = w[3], w[2]
    return [(w[d + 2 * k], w[d + 2 * k + 1]) for k in range(nb)]


def b2_paths(b2):
    """Path pool: word offset -> (count, items) record. Paths list 1-based member numbers (first =
    top level); the same pool also holds parameter values as 1-word records."""
    i, paths = 13, {}
    while i < b2[2]:
        n = b2[i]
        paths[i] = list(b2[i + 1: i + 1 + n])
        i += n + 1
    assert i == b2[2], "path pool does not end at the node tree"
    return paths


def b2_root_kids(b2):
    tl = b2[2]
    root = tuple(b2[tl: tl + 4])
    return root, {tl + 4 + 4 * k: b2[tl + 4 + 4 * k] for k in range(root[3])}


def check_stock(b0, b2):
    ctab = b0[0x10]
    i = COMP - 0x600000
    assert tuple(b0[ctab + 7 * i: ctab + 7 * i + 7]) == STOCK_HDR, "0x600001's header is not stock"
    mo = STOCK_HDR[3]
    for m, r in STOCK.items():
        assert list(b0[mo + 20 * m: mo + 20 * m + 20]) == r, f"member {m} is not the stock record"
    for off, words in LISTS.items():
        assert list(b0[off: off + len(words)]) == words, f"list at {off:#x} is not stock"
    assert len(b2) == B2_LEN and b2[2] == B2_TREE, "blob 2 is not stock HD2_AppDSP1"
    root, kids = b2_root_kids(b2)
    assert root == B2_ROOT, f"blob 2 root node {root}"
    for w_, (old, new) in B2_REFS.items():
        assert b2[w_] == old, f"blob 2 word {w_} is {b2[w_]}, not {old}"
    # the four words are the only references to a moved member (1-based 198..202)
    moved = set(range(MOVE_FROM + 1, MOVE_FROM + 6))
    paths = b2_paths(b2)
    hit_p = {p: v for p, v in paths.items() if v and v[0] in moved}
    hit_t = {a: s for a, s in kids.items() if s in moved}
    assert hit_p == {57: [199], 59: [200]}, f"paths naming a moved member: {hit_p}"
    assert hit_t == {3022: 200, 3026: 199}, f"tree children naming a moved member: {hit_t}"


def member_types(b0):
    ctab = b0[0x10]
    i = COMP - 0x600000
    n, mo = b0[ctab + 7 * i + 2], b0[ctab + 7 * i + 3]
    return [b0[mo + 20 * m + 6] for m in range(n)]


def apply(e5):
    """Entry 5 (swapped bytes) -> (new Entry 5 bytes, report lines)."""
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    dirs = directory(w)
    (l0, o0), (l2, o2) = dirs[0], dirs[BLOB_DSP1]
    b0, b2 = w[o0: o0 + l0], w[o2: o2 + l2]
    check_stock(b0, b2)
    old_types = member_types(b0)
    old_sums = {g: sums(b0, g) for g in GRAPHS}
    heap = [max(old_sums[g][k] for g in GRAPHS) for k in (0, 1)]

    mo = STOCK_HDR[3]
    table = [list(b0[mo + 20 * m: mo + 20 * m + 20]) for m in range(N_OLD)]
    new = new_records()
    table = table[:MOVE_FROM] + [new[m] for m in range(197, 202)] + table[202:] + \
        [new[m] for m in range(MOVE_TO, MOVE_TO + 5)]
    assert len(table) == N_NEW
    words = [x for r in table for x in r]

    # append the table to Blob 0 (blobs after it move up by len(words))
    n = len(words)
    d, nb = w[3], w[2]
    end = o0 + l0
    out = w[:end] + words + w[end:]
    out[d] = l0 + n
    for k in range(1, nb):
        if dirs[k][1] >= end:
            out[d + 2 * k + 1] = dirs[k][1] + n
    out[5] = len(out)
    new_mo = l0                                        # the table's offset inside Blob 0
    ctab = b0[0x10]
    i = COMP - 0x600000
    out[o0 + ctab + 7 * i + 2] = N_NEW
    out[o0 + ctab + 7 * i + 3] = new_mo

    dirs2 = directory(out)
    (l0n, o0n), (l2n, o2n) = dirs2[0], dirs2[BLOB_DSP1]
    for w_, (old, new_v) in B2_REFS.items():
        assert out[o2n + w_] == old
        out[o2n + w_] = new_v

    nb0, nb2 = out[o0n: o0n + l0n], out[o2n: o2n + l2n]
    verify(b0, b2, nb0, nb2, old_types, heap)
    rep = [f"phones-ret34b TEST: 0x600001 now {N_NEW} members (table at Blob 0 +{new_mo:#x}, {n} words appended)",
           "  197..201: rx ch26->b4, rx ch27->b5 (fillers), rx ch26->b4, rx ch27->b5, write b4/b5 -> bus 10 (always on)",
           "  238..242: stock 197..201 (headphone group) moved; blob 2 words 58, 60, 3022, 3026 renumbered",
           f"  DSP1 graph DM/PM {sums(nb0, COMP)[:2]} within heaps {heap}"]
    return struct.pack('<%dI' % len(out), *out), rep


def verify(b0, b2, nb0, nb2, old_types, heap):
    err = pa.sharc_blob0_check(nb0, BLOB0_CAP)
    assert err is None, err
    # Blob 0: only 0x600001's header changed among the old words
    ctab = b0[0x10]
    hdr = ctab + 7 * (COMP - 0x600000)
    diff = [k for k in range(len(b0)) if b0[k] != nb0[k]]
    assert diff == [hdr + 2, hdr + 3], f"old Blob 0 words changed: {diff[:8]}"
    # blob 2: only the four reference words changed
    diff2 = [k for k in range(len(b2)) if b2[k] != nb2[k]]
    assert sorted(diff2) == sorted(B2_REFS), f"blob 2 words changed: {diff2}"
    # the new table
    t = member_types(nb0)
    assert t[:197] == old_types[:197] and t[202:238] == old_types[202:238]
    assert t[197:202] == [0x232b, 0x232b, 0x232b, 0x232b, 0x25e8]
    assert t[238:243] == old_types[197:202]
    n_mo = nb0[hdr + 3]
    m = lambda k: nb0[n_mo + 20 * k: n_mo + 20 * k + 20]
    lst = lambda o, c: list(nb0[o: o + c])
    for k in list(range(0, 197)) + list(range(202, 238)):
        assert m(k) == list(b0[STOCK_HDR[3] + 20 * k: STOCK_HDR[3] + 20 * k + 20]), f"member {k} changed"
    for k in range(5):
        a, s = m(MOVE_TO + k), list(STOCK[MOVE_FROM + k])
        assert a[0] == a[5] == MOVE_TO + k and a[1:5] == s[1:5] and a[6:] == s[6:]
    for k, ch, buf in ((197, 26, 4), (198, 27, 5), (199, 26, 4), (200, 27, 5)):
        r = m(k)
        assert (r[0], r[5], r[1], r[7], lst(r[10], r[9]), lst(r[12], 2)) == (k, k, 0, 0, [buf], [1, ch])
    r = m(201)
    assert (r[0], r[5], r[1], lst(r[8], r[7]), r[9], lst(r[12], 2)) == (201, 201, 0, [4, 5], 0, [1, 10])
    # every path / root tree child still names a member of the same type
    paths_o, paths_n = b2_paths(b2), b2_paths(nb2)
    assert paths_o.keys() == paths_n.keys()
    for p in paths_o:          # (the pool also holds values as 1-word records; only 1..238 can name a member)
        if paths_o[p] and 1 <= paths_o[p][0] <= N_OLD:
            assert old_types[paths_o[p][0] - 1] == t[paths_n[p][0] - 1], f"path {p} changed type"
    _, ko = b2_root_kids(b2)
    _, kn = b2_root_kids(nb2)
    for a in ko:
        if ko[a] >= 1:
            assert old_types[ko[a] - 1] == t[kn[a] - 1], f"tree node at {a} changed type"
    # memory: DSP1's graph within the heaps the build sized
    s = sums(nb0, COMP)
    assert s[0] <= heap[0] and s[1] <= heap[1], f"DSP1 graph {s[:2]} > heaps {heap}"


def main():
    src, out = sys.argv[1], sys.argv[2]
    data, _ = pa.load_l6ia_from_any(src)
    new5, rep = apply(pa.get_entry_swapped(data, 5))
    img, _, _ = l6ia.rebuild_archive(data, {5: new5})
    open(out, "wb").write(img)
    for line in rep:
        print(line)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
