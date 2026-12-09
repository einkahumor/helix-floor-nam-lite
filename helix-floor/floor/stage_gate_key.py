#!/usr/bin/env python3
"""TEST build stage: Hard Gate Mono keyed by the dry guitar (docs/GATE_KEY_TEST.md).

Hard Gate Mono (HD2_GateHardGateMono, composite 0x6000e0, no other user) feeds its gate core
(member 2, 0x23f0, inputs [audio 0, key 1]) a tap of its own input (member 1, buffer 0 -> 1).
Member 1 becomes a Guitar_In primitive (0x2a94, init 1 = 2) writing buffer 1, copied from the
path-input selector's (0x600002 member 0) without its connection records. Its init list [1, 2]
is appended to Blob 0. Member count and numbering stay, so the model blob is untouched.

DSP0 (path 1) only: DSP1 has no hardware inputs.

usage: stage_gate_key.py <in.l6ia> <out.l6ia>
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
import stage_phones_ret34b as t2  # noqa: E402

E_DB, E_GL = 4, 5
MODEL = "HD2_GateHardGateMono"
GATE = 0x6000e0
GATE_HDR = (0, 2, 5)                       # n_in, n_out, n_members
KEY = 1                                    # the member replaced
SRC = (0x600002, 0)                        # the stock Guitar_In copied
GUITAR_IN, CHANNEL, DM = 0x2a94, 2, 3


def header(b0, comp):
    ct = b0[0x10]
    return list(b0[ct + 7 * (comp - 0x600000): ct + 7 * (comp - 0x600000) + 7])


def record(b0, comp, m):
    mo = header(b0, comp)[3]
    return mo + 20 * m, list(b0[mo + 20 * m: mo + 20 * m + 20])


def check_stock(b0):
    h = header(b0, GATE)
    assert tuple(h[:3]) == GATE_HDR, f"gate composite header {h}"
    _, tap = record(b0, GATE, KEY)
    assert tap[0] == tap[5] == KEY and tap[1] == 0 and tap[4] == 1 and tap[6] == 0, "member 1 is not the stock tap"
    assert tap[7] == 1 and b0[tap[8]] == 0 and tap[9] == 1 and b0[tap[10]] == 1 and tap[11] == 0, "tap buffers 0 -> 1"
    assert tap[13:] == [0] * 7, "tap sizes"
    _, core = record(b0, GATE, 2)
    assert core[6] == 0x23f0 and core[7] == 2 and b0[core[8]: core[8] + 2] == [0, 1], "gate core [0, 1]"
    _, src = record(b0, *SRC)
    assert src[6] == GUITAR_IN and src[4] == 0 and src[7] == 0 and src[9] == 1, "source Guitar_In"
    assert src[11] == 1 and b0[src[12]: src[12] + 2] == [1, CHANNEL], "source init [1, 2]"
    assert src[13:] == [DM] + [0] * 6, "source sizes DM 3"
    return tap, src


def key_record(tap, init_off):
    r = list(tap)                          # keep index, parent, list pointers (counts decide)
    r[1] = 0                               # no connections: always on
    r[4] = 0                               # a primitive, not a tap
    r[6] = GUITAR_IN
    r[7] = 0                               # no inputs
    r[11], r[12] = 1, init_off             # init 1 = guitar channel
    r[13] = DM
    return r


def model_blob(e4, e5w):
    db = pa.parse_entry3_full(e4)
    m = [x for x in db['models'] if x['name'] == MODEL]
    assert len(m) == 1, MODEL
    k = m[0]['blob_index']
    ln, off = t2.directory(e5w)[k]
    b = e5w[off: off + ln]
    assert b[0] == 3 and b[b[2] + 1] == GATE, f"blob {k} is not the Hard Gate Mono's"
    return k, b


def no_refs_to_key(b):
    """Every path the model blob uses (pins, sub-binding, the map's relocated path words) must not
    address member 1 (1-based path [2, ...]); the node tree must not override it. Returns the hits."""
    paths = t2.b2_paths(b)
    used = {b[b[10] + 4 * j] for j in range(b[11])}                 # pins: (path, pid, value, cnt)
    used |= {b[b[8] + 2 * j] for j in range(b[9])}                  # sub-binding: (path, value)
    used |= {b[b[b[4] + 2 * j + 1]] for j in range(b[5])}           # relocation targets: path words
    assert used <= set(paths), f"unknown path offsets {sorted(used - set(paths))}"
    tl, cnt = b[2], b[3]
    tree = [b[tl + 4 * j] for j in range(1, cnt)]                   # override slots, 1-based members
    assert KEY + 1 not in tree, "node tree overrides member 1"
    return sorted(o for o in used if paths[o] and paths[o][0] == KEY + 1)


def apply(e5, e4):
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    dirs = t2.directory(w)
    l0, o0 = dirs[0]
    b0 = w[o0: o0 + l0]
    tap, _ = check_stock(b0)
    k, mb = model_blob(e4, w)
    hits = no_refs_to_key(mb)
    assert not hits, f"model blob {k} refers to member 1 at {hits}"
    heap = [max(sums(b0, g)[i] for g in GRAPHS) for i in (0, 1)]

    init_off = l0                          # appended: [1, 2]
    words = [1, CHANNEL]
    roff, _ = record(b0, GATE, KEY)
    new_rec = key_record(tap, init_off)

    d = w[3]
    end = o0 + l0
    assert d < end, "the directory is before Blob 0's end"
    out = w[:end] + words + w[end:]
    out[d] = l0 + len(words)
    for j in range(1, w[2]):
        if dirs[j][1] >= end:
            out[d + 2 * j + 1] = dirs[j][1] + len(words)
    out[5] = len(out)
    out[o0 + roff: o0 + roff + 20] = new_rec

    l0n, o0n = t2.directory(out)[0]
    nb0 = out[o0n: o0n + l0n]
    verify(b0, nb0, heap, roff, new_rec)
    return struct.pack('<%dI' % len(out), *out)


def verify(b0, nb0, heap, roff, new_rec):
    pa.sharc_blob0_check(nb0, max_words=BLOB0_CAP)
    assert len(nb0) == len(b0) + 2
    diff = [i for i in range(len(b0)) if b0[i] != nb0[i]]
    assert set(diff) <= set(range(roff, roff + 20)), "only member 1's record changed"
    _, r = record(nb0, GATE, KEY)
    assert r == new_rec and r[6] == GUITAR_IN and r[1] == 0 and r[7] == 0
    assert nb0[r[12]: r[12] + 2] == [1, CHANNEL] and nb0[r[10]] == 1, "init [1, 2], out [1]"
    for m in (0, 2, 3, 4):
        assert record(nb0, GATE, m)[1] == record(b0, GATE, m)[1], f"member {m} changed"
    assert [max(sums(nb0, g)[i] for g in GRAPHS) for i in (0, 1)] == heap, "system graph heap sums changed"


def main():
    src, out = sys.argv[1], sys.argv[2]
    data, _ = pa.load_l6ia_from_any(src)
    e4 = pa.get_entry_swapped(data, E_DB)
    new5 = apply(pa.get_entry_swapped(data, E_GL), e4)
    img, _, _ = l6ia.rebuild_archive(data, {E_GL: new5})
    open(out, "wb").write(img)
    print(f"gate-key: {MODEL} ({GATE:#x}) member {KEY}: tap -> Guitar_In ch {CHANNEL} (DM {DM}); Blob 0 +2 words")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
