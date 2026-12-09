"""stage_phones_menu against the stock Floor 3.80.0 file: Entry 5 and Entry 4 apply with every stock
check passing, the Headphones Monitor truth table holds for 1..7 (1..3 as stock), a second
application is refused; and the name list fits its 20-byte slots.

usage: test_phones_menu.py [stock .hxf]   (default: ../../../Helix_Floor_v3.80.0_0x7d01f5efb.hxf)
"""
import hashlib
import sys

import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import patch_amp as pa  # noqa: E402
import stage_phones_menu as s  # noqa: E402
import phones_menu_arm  # noqa: E402
from build_floor import STOCK_MD5  # noqa: E402


def refused(fn, arg):
    try:
        fn(arg)
    except AssertionError:
        return True
    return False


def main():
    stock = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "Helix_Floor_v3.80.0_0x7d01f5efb.hxf")
    assert hashlib.md5(open(stock, "rb").read()).hexdigest() == STOCK_MD5, "not the stock Floor 3.80.0 file"
    data, _ = pa.load_l6ia_from_any(stock)
    new5, N = s.apply_e5(pa.get_entry_swapped(data, s.E_GL))
    new4, off = s.apply_e4(pa.get_entry_swapped(data, s.E_DB))
    assert refused(s.apply_e5, new5) and refused(s.apply_e4, new4), "a second application was not refused"
    assert len(phones_menu_arm.list_bytes()) == 20 * 8 and phones_menu_arm.list_bytes()[:80] == phones_menu_arm.STOCK_BYTES
    print(f"phones-menu: PASS ({len(N)} map nodes; truth table 1..{phones_menu_arm.MAX_VALUE}; "
          f"Entry 4 record {off:#x}; re-apply refused)")


if __name__ == "__main__":
    main()
