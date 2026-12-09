#!/usr/bin/env python3
"""Hard Gate Mono's Key value 1 shows "Guitar" instead of "DI" (owner, 2026-11-24: the DI key reads only the
Guitar In jack). Display only: the stored value stays 1, presets are unchanged. Rides along with Listen test 1
(docs/KEY_LISTEN_TEST13.md) on its own flag. "Guitar" is a stock string (Horizon Gate's Mode: Bass / Guitar).

Entry 4: the Key parameter's meta record {"1": "DI"} -> {"1": "Guitar"}; nothing else.

usage: stage_key_label.py <in.l6ia> <out.l6ia>
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402

E_DB = 4
MODEL = "HD2_GateHardGateMono"
OLD, NEW = "DI", "Guitar"


def apply_e4(e4):
    e = bytearray(e4)
    db = pa.parse_entry3_full(bytes(e))
    m = pa.find_model(db, MODEL)
    (k,) = [i for i, p in enumerate(m['params']) if p['name'] == "Key"]
    assert m['params'][k]['meta'] == {'displayType': 'list', '0': 'Self', '1': OLD}, m['params'][k]['meta']
    idx = {}
    for i, s in enumerate(db['strings']):
        idx.setdefault(s, i)
    assert NEW in idx, f"{NEW!r} is not a stock string"
    r = struct.unpack_from('<5I3i', e, m['words'][11] + 32 * k)
    hits = []
    for j in range(r[0]):
        a = r[1] + 12 * j
        key, typ, val = struct.unpack_from('<3I', e, a)
        if key == idx["1"]:
            assert typ == 7 and val == idx[OLD]
            hits.append(a)
    (a,) = hits
    struct.pack_into('<I', e, a + 8, idx[NEW])
    return bytes(e), a


def verify(old, new):
    a, b = pa.parse_entry3_full(old), pa.parse_entry3_full(new)
    assert a['strings'] == b['strings']
    for ma, mb_ in zip(a['models'], b['models']):
        if ma['name'] != MODEL:
            assert repr(ma['params']) == repr(mb_['params']), ma['name']
            continue
        for p, q in zip(ma['params'], mb_['params']):
            if p['name'] == "Key":
                assert q['meta'] == {**p['meta'], '1': NEW}
                assert {x: y for x, y in p.items() if x != 'meta'} == {x: y for x, y in q.items() if x != 'meta'}
            else:
                assert repr(p) == repr(q)
    diff = [i for i in range(len(old)) if old[i] != new[i]]
    assert len(old) == len(new) and len(diff) <= 4, diff


def main():
    src, dst = [x for x in sys.argv[1:] if not x.startswith("--")]
    data, _ = pa.load_l6ia_from_any(src)
    e4 = pa.get_entry_swapped(data, E_DB)
    new4, at = apply_e4(e4)
    verify(e4, new4)
    img, _, _ = l6ia.rebuild_archive(data, {E_DB: new4})
    for j in range(16):
        if j == E_DB:
            continue
        try:
            assert pa.get_entry_swapped(img, j) == pa.get_entry_swapped(data, j), f"Entry {j} changed"
        except IndexError:
            break
    open(dst, "wb").write(img)
    print(f"key-label: {MODEL} Key value 1 \"{OLD}\" -> \"{NEW}\" (Entry 4 meta record {at:#x}; stored values unchanged)")
    print(f"wrote {dst}")


if __name__ == "__main__":
    main()
