#!/usr/bin/env python3
"""SHARC (DSP) disassembly of a range, through hxtra's visa_dis.py.
Usage: sharcdis.py [--hxf file] [--pm] <start hex> <end hex>
  --pm: ISA program memory (the stock primitives, e.g. 0x8c100..0x8ef86; executor 0x8cbd1)
  without: VISA (e.g. 0x600000..0x61a0de; map setup 0x17a95b)
Default file: the stock 3.80.0 .hxf. Needs ~/Code/hxtra (tools/sharc/visa_dis.py)."""
import os
import subprocess
import sys
from _common import STOCK, HXTRA_SHARC

args = sys.argv[1:]
path = STOCK
if "--hxf" in args:
    i = args.index("--hxf"); path = args[i + 1]; del args[i:i + 2]
if not os.path.exists(os.path.join(HXTRA_SHARC, "visa_dis.py")):
    sys.exit(f"visa_dis.py not found in {HXTRA_SHARC}")
sys.exit(subprocess.call([sys.executable, "visa_dis.py", "--hxf", os.path.abspath(path)] + args, cwd=HXTRA_SHARC))
