"""Read and check a Helix Floor .hxf, and build the flash plan: the host's messages, in order, as the Line 6
Updater sends them (docs/USB_CAPTURE.md "Decoded: the flash sequence"). No USB here.

A message is one command body: `aa0000NN` + fields (little-endian u32). A part message is followed by its data
in the same message (it spans several frames; frames are the transport's business).

usage (from helix-floor/):  ../.venv/bin/python flasher/hxf_plan.py <file.hxf>    (checks it, prints the plan)
"""
import hashlib
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "floor"))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import hxf  # noqa: E402
import l6ia  # noqa: E402

PART_BYTES = 16384              # the unit's part size: its 76-byte answer to aa000005 says 0x1000 words
ENTRIES = 16                    # the Floor's L6IA (3.80.0 stock and our builds)
ALLOWED_TYPES = {2, 3, 6}       # main app, its copy, data. Type 1 (boot image) is refused: never the bootloader.
EH = 0x24                       # L6IA entry header


def cmd(n, *words):
    return bytes([0xaa, 0, 0, n]) + struct.pack(f"<{len(words)}I", *words)


SETUP = [cmd(1), cmd(3), cmd(2)]        # sent as recorded; meaning not decoded yet
FINISH_ENTRY = cmd(9)
START_ENTRY = cmd(6)
RESTART = cmd(0x0a, 1, 0)


class HxfError(Exception):
    pass


def load(path):
    """-> (l6ia bytes, entries); raises HxfError if the file fails any check."""
    try:
        return _load(path)
    except HxfError:
        raise
    except (OSError, zlib.error, struct.error, ValueError, AssertionError, IndexError, KeyError) as e:
        raise HxfError(f"unreadable or damaged file ({type(e).__name__}: {e})")


def _load(path):
    raw = open(path, "rb").read()
    chunks = {c: b for c, p, s, b in hxf._chunks(raw)}
    for c in (b"HEAD", b"dinf", b"data"):
        if c not in chunks:
            raise HxfError(f"no {c.decode()} chunk: not a .hxf")
    data = zlib.decompress(chunks[b"data"])
    head = chunks[b"HEAD"]
    if struct.unpack_from(">I", head, 16)[0] != len(data) or head[20:36] != hashlib.md5(data).digest():
        raise HxfError("the HEAD chunk's length / MD5 don't match the image")
    if data[:4] != b"L6IA":
        raise HxfError("payload is not an L6IA image")
    entries = l6ia.parse(data)
    if len(entries) != ENTRIES:
        raise HxfError(f"{len(entries)} entries, expected {ENTRIES}")
    for i, e in enumerate(entries):
        if e["index"] != i:
            raise HxfError(f"entry {i} has index {e['index']}")
        if e["type"] not in ALLOWED_TYPES:
            raise HxfError(f"entry {i} has type {e['type']} (allowed {sorted(ALLOWED_TYPES)}): refusing")
        body = entry_body(data, e)
        if l6ia.fletcher_words(body) != (e["h1"], e["h2"]):
            raise HxfError(f"entry {i}: sums don't match its header")
        if zlib.crc32(l6ia.swap32(body[0x200:])) != e["crc32"]:
            raise HxfError(f"entry {i}: payload CRC32 doesn't match its sub-header")
    end = entries[-1]["payload_off"] + entries[-1]["payload_len"]
    if end != len(data):
        raise HxfError(f"{len(data) - end} bytes after the last entry")
    return data, entries


def entry_body(data, e):
    """The entry as sent: sub-header + payload (everything after the 0x24-byte entry header), big-endian words."""
    return data[e["off"] + EH: e["payload_off"] + e["payload_len"]]


def parts(data, e):
    """-> list of part messages for one entry: aa000007 <part> <a> <b> <words> + the piece, byte-swapped."""
    body = entry_body(data, e)
    out = []
    for k in range(0, len(body), PART_BYTES):
        piece = body[k:k + PART_BYTES]
        a, b = l6ia.fletcher_words(piece)
        out.append(cmd(7, k // PART_BYTES, a, b, len(piece) // 4) + l6ia.swap32(piece))
    return out


def plan(data, entries):
    """-> list of (label, message) for the whole flash after the channel is open and the version read."""
    msgs = [(f"setup aa0000{m[3]:02x}", m) for m in SETUP]
    msgs += [(f"query entry {e['index']}", cmd(4, e["index"])) for e in entries]
    for e in entries:
        i = e["index"]
        msgs.append((f"entry {i} begin", cmd(5, i, 0, e["words"], e["h1"], e["h2"], 0, 0)))
        msgs.append((f"entry {i} start", START_ENTRY))
        msgs += [(f"entry {i} part {k}", m) for k, m in enumerate(parts(data, e))]
        msgs.append((f"entry {i} end", FINISH_ENTRY))
    msgs.append(("restart", RESTART))
    return msgs


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        data, entries = load(argv[0])
    except HxfError as err:
        print(f"REFUSED: {err}")
        return 1
    print(f"{argv[0]}: MD5 {hashlib.md5(open(argv[0], 'rb').read()).hexdigest()}, L6IA {len(data):,} bytes, checks OK")
    total = 0
    for e in entries:
        n = -(-(e["words"] * 4) // PART_BYTES)
        total += n
        print(f"  entry {e['index']:2d}  type {e['type']}  {e['words'] * 4:>11,} bytes  {n:5d} parts")
    print(f"  {total} parts, {len(plan(data, entries))} messages")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
