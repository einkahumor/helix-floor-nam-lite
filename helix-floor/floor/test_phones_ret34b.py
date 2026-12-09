"""stage_phones_ret34b against the stock Floor 3.80.0 file: the stock checks pass, the new graph
decodes as planned (apply() verifies it), and a second application is refused.

usage: test_phones_ret34b.py [stock .hxf]   (default: ../../../Helix_Floor_v3.80.0_0x7d01f5efb.hxf)
"""
import hashlib
import sys

import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import patch_amp as pa  # noqa: E402
import stage_phones_ret34b as s  # noqa: E402
from build_floor import STOCK_MD5  # noqa: E402


def main():
    stock = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "Helix_Floor_v3.80.0_0x7d01f5efb.hxf")
    assert hashlib.md5(open(stock, "rb").read()).hexdigest() == STOCK_MD5, "not the stock Floor 3.80.0 file"
    data, _ = pa.load_l6ia_from_any(stock)
    new5, rep = s.apply(pa.get_entry_swapped(data, 5))
    try:
        s.apply(new5)
    except AssertionError:
        pass
    else:
        raise AssertionError("a second application was not refused")
    print("phones-ret34b: PASS (" + rep[0].split(": ", 1)[1] + "; re-apply refused)")


if __name__ == "__main__":
    main()
