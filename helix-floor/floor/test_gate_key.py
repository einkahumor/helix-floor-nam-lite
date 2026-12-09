"""stage_gate_key against the stock Floor 3.80.0 file: applies with every stock check passing, nothing
in the Hard Gate Mono's model blob addresses the replaced member, and a second application is refused.

usage: test_gate_key.py [stock .hxf]   (default: ../../../Helix_Floor_v3.80.0_0x7d01f5efb.hxf)
"""
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import patch_amp as pa  # noqa: E402
import stage_gate_key as s  # noqa: E402
from build_floor import STOCK_MD5  # noqa: E402


def main():
    stock = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "Helix_Floor_v3.80.0_0x7d01f5efb.hxf")
    assert hashlib.md5(open(stock, "rb").read()).hexdigest() == STOCK_MD5, "not the stock Floor 3.80.0 file"
    data, _ = pa.load_l6ia_from_any(stock)
    e4, e5 = pa.get_entry_swapped(data, s.E_DB), pa.get_entry_swapped(data, s.E_GL)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    k, b = s.model_blob(e4, w)
    assert s.no_refs_to_key(b) == []
    new5 = s.apply(e5, e4)
    try:
        s.apply(new5, e4)
        raise SystemExit("a second application was not refused")
    except AssertionError:
        pass
    print(f"gate-key: PASS (model blob {k}; Entry 5 +{len(new5) - len(e5)} bytes; re-apply refused)")


if __name__ == "__main__":
    main()
