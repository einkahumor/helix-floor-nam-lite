#!/usr/bin/env python3
"""Test build 10A (docs/GATE_KEY_TEST10A.md): build 6 with only the Hard Gate Mono's model blob rewritten
into the stock layout by model_blob.py, nothing added, nothing renumbered.

Builds 7..9 (key filters) left every gate knob without effect. This build tells whether the stock-layout
rewrite alone causes that. The blob's meaning (model_blob.semantic: values, tree, map, init records,
relocation order, sub list) must be unchanged; only where things sit changes (build 3's values appended
after the sub list move into the value region, every ref following them). Nothing else in the image changes.

usage: stage_gate_relayout.py <in.l6ia> <out.l6ia>
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
import model_blob as mb  # noqa: E402
import stage_phones_ret34b as t2  # noqa: E402
import stage_phones_menu as pmenu  # noqa: E402
from stage_gate_key2 import table, evaluate_key, GATE, CORE  # noqa: E402
from stage_bus_peek import PEEK  # noqa: E402

E_DB, E_GL = 4, 5
MODEL = "HD2_GateHardGateMono"


def main():
    src, dst = [a for a in sys.argv[1:] if not a.startswith("--")]
    data, _ = pa.load_l6ia_from_any(src)
    e5 = pa.get_entry_swapped(data, E_GL)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    l0, o0 = t2.directory(w)[0]
    assert [r[6] for r in table(w[o0: o0 + l0], GATE)] == [0, 0, PEEK, CORE, 0x80, 0], "the gate is not build 6's"
    k = pa.find_model(pa.parse_entry3_full(pa.get_entry_swapped(data, E_DB)), MODEL)['blob_index']
    lk, ok = t2.directory(w)[k]
    blob = w[ok: ok + lk]
    assert blob[blob[2] + 1] == GATE, f"blob {k} is not the Hard Gate Mono's"
    old = mb.Blob.load(blob)
    assert not mb.stock_rules(old), mb.stock_rules(old)
    new = old.dump()
    assert new != blob, "the blob is already in the stock layout"
    x = mb.Blob.load(new)
    assert x.dump() == new, "the rewrite does not round-trip"
    assert mb.semantic(x) == mb.semantic(mb.Blob.load(blob)), "the rewrite changed the blob's meaning"
    assert not mb.stock_rules(x), mb.stock_rules(x)
    for key in (0, 1):
        assert evaluate_key(new, key) == key, "Key no longer drives root port 0"
    assert len(new) == len(blob)
    out = pmenu.replace_blob(w, k, new)
    for j, (ln, off) in enumerate(t2.directory(w)):
        lj, oj = t2.directory(out)[j]
        assert out[oj: oj + lj] == (new if j == k else w[off: off + ln]), f"blob {j}"
    img, _, _ = l6ia.rebuild_archive(data, {E_GL: struct.pack('<%dI' % len(out), *out)})
    for j in range(16):
        try:
            a, b = pa.get_entry_swapped(img, j), pa.get_entry_swapped(data, j)
        except IndexError:
            break
        assert j == E_GL or a == b, f"Entry {j} changed"
    open(dst, "wb").write(img)
    moved = sum(1 for i in range(len(blob)) if blob[i] != new[i])
    print(f"gate-relayout: blob {k} rewritten in the stock layout ({len(blob)} words, {moved} words differ), "
          f"meaning unchanged, stock rules hold; nothing else changed")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
