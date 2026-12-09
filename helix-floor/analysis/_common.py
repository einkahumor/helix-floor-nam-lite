"""Shared setup for the analysis tools: import paths (floor/ and the upstream tools) and loaders.
Every tool here is read-only: it reads .hxf / .l6ia files and prints."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FLOOR = os.path.join(os.path.dirname(HERE), "floor")
sys.path.insert(0, FLOOR)
from upstream import TOOLS, SHARC  # noqa: E402
sys.path.insert(0, TOOLS)
import patch_amp as pa  # noqa: E402
import stage_phones_ret34b as t2  # noqa: E402

STOCK = os.environ.get("HELIX_STOCK", os.path.expanduser("~/Code/Helix_Floor_v3.80.0_0x7d01f5efb.hxf"))
HXTRA_SHARC = os.path.expanduser("~/Code/hxtra/tools/sharc")   # visa_dis.py (SHARC disassembler)


def load(path):
    """-> (l6ia bytes, Entry 5 as words, Entry 5 blob directory [(len, off)], Blob 0 words)."""
    data, _ = pa.load_l6ia_from_any(path)
    e5 = pa.get_entry_swapped(data, 5)
    w = list(struct.unpack('<%dI' % (len(e5) // 4), e5))
    d = t2.directory(w)
    l0, o0 = d[0]
    return data, w, d, w[o0:o0 + l0]


def model_blob(path, name):
    """The model blob of model `name` (e.g. HD2_GateHardGateMono), parsed."""
    import model_blob as mb
    data, w, d, _ = load(path)
    k = pa.find_model(pa.parse_entry3_full(pa.get_entry_swapped(data, 4)), name)['blob_index']
    ln, off = d[k]
    return mb.Blob.load(w[off:off + ln])


def main_image(path):
    """Entry 0 (the ARM main program) as stage_main.Image."""
    import stage_main as smain
    data, _ = pa.load_l6ia_from_any(path)
    return smain.Image(pa.get_entry_swapped(data, 0))
