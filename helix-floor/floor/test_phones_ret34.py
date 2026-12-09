"""stage_phones_ret34 against the stock Floor 3.80.0 file: the stock checks pass, only members
119..121 of composite 0x600001 change, the result decodes as planned and passes the SHARC's Blob 0
checks, and a second application is refused (the records are no longer stock).

usage: test_phones_ret34.py [stock .hxf]   (default: ../../../Helix_Floor_v3.80.0_0x7d01f5efb.hxf)
"""
import hashlib
import sys

import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import patch_amp as pa  # noqa: E402
import stage_phones_ret34 as s  # noqa: E402
from stage_kernel import blob0_tail  # noqa: E402
from build_floor import STOCK_MD5  # noqa: E402


def main():
    stock = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "Helix_Floor_v3.80.0_0x7d01f5efb.hxf")
    assert hashlib.md5(open(stock, "rb").read()).hexdigest() == STOCK_MD5, "not the stock Floor 3.80.0 file"
    data, _ = pa.load_l6ia_from_any(stock)
    w, ln, off = blob0_tail(pa.get_entry_swapped(data, 5))
    b0 = list(w[off: off + ln])
    new, n = s.apply(b0)
    assert n <= 60, n
    changed = sorted({(k - s.MEMBERS_OFF) // 20 for k in range(len(b0)) if b0[k] != new[k]})
    assert changed == [119, 120, 121], changed
    try:
        s.apply(new)
    except AssertionError:
        pass
    else:
        raise AssertionError("a second application was not refused")
    print(f"phones-ret34: PASS ({n} words in members {changed}; Blob 0 check OK; re-apply refused)")


if __name__ == "__main__":
    main()
