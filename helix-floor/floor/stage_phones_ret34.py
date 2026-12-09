#!/usr/bin/env python3
"""TEST build stage: FX Return 3/4 always added to the headphones (docs/PHONES_RET34_TEST.md).

Composite 0x600001 (DSP1's system graph) in Blob 0 (Entry 5). Three member records are rewritten
in place, so no member moves:

  119  LinkPort_Receive ch 36 -> b0   becomes  LinkPort_Receive ch 26 (Return 3) -> b4
  120  0x23a2 sink of b0               becomes  LinkPort_Receive ch 27 (Return 4) -> b5
  121  LinkPort_Receive ch 37 -> b0   becomes  stereo bus write b4/b5 -> bus 10 (headphones), no enable binding

Each new record points only at lists that already exist in Blob 0; no list is edited. Every
record and list word used is checked against its stock value first.

usage: stage_phones_ret34.py <in.l6ia> <out.l6ia>
"""
import struct
import sys

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
from stage_kernel import blob0_tail  # noqa: E402
from stage_model import BLOB0_CAP  # noqa: E402

COMP = 0x600001
N_MEMBERS = 238
MEMBERS_OFF = 0x1fed                 # 8173: the composite's member table in Blob 0 (stock and NAM builds)

# Stock member records (20 words each), as in the Floor 3.80.0 file.
STOCK = {
    58:  [0x3a, 0, 0x33b3, 0, 0, 0x3a, 0x232b, 0, 0x33b0, 1, 0x33b0, 1, 0x33b1, 1, 0, 0, 0, 0, 0, 0],
    59:  [0x3b, 0, 0x33b6, 0, 0, 0x3b, 0x232b, 0, 0x33b3, 1, 0x33b3, 1, 0x33b4, 1, 0, 0, 0, 0, 0, 0],
    119: [0x77, 0, 0x355c, 0, 0, 0x77, 0x232b, 0, 0x3559, 1, 0x3559, 1, 0x355a, 1, 0, 0, 0, 0, 0, 0],
    120: [0x78, 0, 0x3565, 0, 0, 0x78, 0x23a2, 1, 0x355c, 0, 0x355d, 4, 0x355d, 0xd, 0, 0, 0, 0, 0, 1],
    121: [0x79, 0, 0x3568, 0, 0, 0x79, 0x232b, 0, 0x3565, 1, 0x3565, 1, 0x3566, 1, 0, 0, 0, 0, 0, 0],
    122: [0x7a, 0, 0x3571, 0, 0, 0x7a, 0x23a2, 1, 0x3568, 0, 0x3569, 4, 0x3569, 0xd, 0, 0, 0, 0, 0, 2],
    177: [0xb1, 3, 0x36c6, 0, 0, 0xb1, 0x25e8, 2, 0x36c2, 0, 0x36c4, 1, 0x36c4, 1, 0, 0, 0, 0, 0, 0],
    201: [0xc9, 0, 0x3769, 0, 0, 0xc9, 0x2aab, 1, 0x3766, 0, 0x3767, 1, 0x3767, 1, 0, 0, 0, 0, 0, 0],
    202: [0xca, 0, 0x376c, 0, 0, 0xca, 0x2618, 0, 0x3769, 1, 0x3769, 1, 0x376a, 1, 0, 0, 0, 0, 0, 0],
}
# Stock list words the new records point at (Blob 0 word offset -> words).
LISTS = {
    0x3769: [4],          # member 202's out list: buffer 4
    0x3766: [5],          # member 201's in list: buffer 5
    0x33b1: [1, 26],      # member 58's init: param 1 = link channel 26 (FX Return 3)
    0x33b4: [1, 27],      # member 59's init: param 1 = link channel 27 (FX Return 4)
    0x36c2: [4, 5],       # member 177's in list: buffers 4, 5
    0x36c4: [1, 10],      # member 177's init: param 1 = bus 10 (the headphone bus)
}
OUT_B4, OUT_B5, INIT_CH26, INIT_CH27 = 0x3769, 0x3766, 0x33b1, 0x33b4


def new_records():
    """The three replacement records (member index -> 20 words)."""
    r119 = list(STOCK[119])
    r119[10], r119[12] = OUT_B4, INIT_CH26                     # out [4], channel 26
    r120 = list(STOCK[59])
    r120[0] = r120[5] = 120
    r120[8] = r120[10] = OUT_B5                                 # (no inputs) out [5]
    r120[12] = INIT_CH27                                        # channel 27
    r121 = list(STOCK[177])
    r121[0] = r121[5] = 121
    r121[1] = 0                                                 # no connection record: always enabled
    return {119: r119, 120: r120, 121: r121}


def comp_members(b0):
    ctab = b0[0x10]
    i = COMP - 0x600000
    n_in, n_out, nm, mo, nb, bo, fl = b0[ctab + 7 * i: ctab + 7 * i + 7]
    return nm, mo


def member(b0, mo, m):
    return list(b0[mo + 20 * m: mo + 20 * m + 20])


def check_stock(b0):
    nm, mo = comp_members(b0)
    assert (nm, mo) == (N_MEMBERS, MEMBERS_OFF), f"composite {COMP:#x}: {nm} members at {mo:#x}, not stock"
    for m, rec in STOCK.items():
        assert member(b0, mo, m) == rec, f"member {m} is not the stock record: {member(b0, mo, m)}"
    for off, words in LISTS.items():
        assert list(b0[off: off + len(words)]) == words, f"list at {off:#x} is not stock"


def apply(b0):
    """Blob 0 (list of words) with the three records rewritten; checks before and after."""
    check_stock(b0)
    out = list(b0)
    for m, rec in new_records().items():
        out[MEMBERS_OFF + 20 * m: MEMBERS_OFF + 20 * m + 20] = rec
    diff = [k for k in range(len(b0)) if b0[k] != out[k]]
    lo, hi = MEMBERS_OFF + 20 * 119, MEMBERS_OFF + 20 * 122
    assert diff and all(lo <= k < hi for k in diff), "words changed outside members 119..121"
    err = pa.sharc_blob0_check(out, BLOB0_CAP)
    assert err is None, err
    verify(out)
    return out, len(diff)


def verify(b0):
    """Decode the patched composite and check the three members and that nothing else moved."""
    nm, mo = comp_members(b0)
    lst = lambda off, n: list(b0[off: off + n])
    r = member(b0, mo, 119)
    assert (r[6], r[7], lst(r[10], r[9]), lst(r[12], 2 * r[11]), r[1]) == (0x232b, 0, [4], [1, 26], 0)
    r = member(b0, mo, 120)
    assert (r[6], r[7], lst(r[10], r[9]), lst(r[12], 2 * r[11]), r[1]) == (0x232b, 0, [5], [1, 27], 0)
    r = member(b0, mo, 121)
    assert (r[6], lst(r[8], r[7]), r[9], lst(r[12], 2 * r[11]), r[1]) == (0x25e8, [4, 5], 0, [1, 10], 0)
    for m in (119, 120, 121):
        assert member(b0, mo, m)[0] == member(b0, mo, m)[5] == m
    # buffers 4/5 are not read between 121 and the next writes of them (125, 126)
    for m in range(122, 126):
        r = member(b0, mo, m)
        assert not ({4, 5} & set(lst(r[8], r[7]))), f"member {m} reads buffer 4/5"


def main():
    src, out = sys.argv[1], sys.argv[2]
    data, _ = pa.load_l6ia_from_any(src)
    e5 = pa.get_entry_swapped(data, 5)
    w, ln, off = blob0_tail(e5)
    b0 = w[off: off + ln]
    new_b0, n = apply(b0)
    w[off: off + ln] = new_b0
    new5 = struct.pack('<%dI' % len(w), *w)
    img, _, _ = l6ia.rebuild_archive(data, {5: new5})
    open(out, "wb").write(img)
    print(f"phones-ret34 TEST: composite {COMP:#x} members 119..121 rewritten ({n} words): "
          "Return 3/4 (link ch 26/27) -> bus 10 (headphones), always on")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
