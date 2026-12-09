"""Frames on the Helix's vendor interface (bulk OUT 0x01 / IN 0x81), as the Line 6 Updater and HX Edit use them.

Layout (Fretwire's docs/protocol.md "Frame layout", checked against our recordings, docs/USB_CAPTURE.md):

    0   u16 LE  len    8 + body length (the significant bytes; the frame is zero-padded to 4 bytes)
    2   u8      0
    3   u8      magic  0x18 normally, 0x28 on a channel's opening frame
    4   u16 LE  src    sender's channel id   (host -> unit: the host's id, e.g. 0x1001; unit -> host: 0x03ef)
    6   u16 LE  dst    receiver's channel id
    8   u8      0
    9   u8      seq    per channel and direction, +1 each frame, wraps at 256
    10  u8      0
    11  u8      cmd    0x02 open, 0x04 data, 0x08 acknowledgement, 0x0c data (variant), 0x10 idle / busy
    12  u32 LE  arg    running count of body bytes this side has received on the channel
    16  ...     body

Pure encoding: no USB here (see transport.py).
"""
import struct
from dataclasses import dataclass

HDR = 16
MAX_FRAME = 512                 # bulk max packet size; a frame never exceeds it
MAX_BODY = MAX_FRAME - HDR      # 496

CMD_OPEN, CMD_DATA, CMD_ACK, CMD_DATA_C, CMD_IDLE = 0x02, 0x04, 0x08, 0x0c, 0x10


@dataclass
class Frame:
    magic: int
    src: int
    dst: int
    seq: int
    cmd: int
    arg: int
    body: bytes
    pad: bytes = b""            # whatever followed the body on the wire (normally zeros up to 4-byte alignment)

    def encode(self) -> bytes:
        n = len(self.body)
        out = struct.pack("<HBBHHBBBBI", 8 + n, 0, self.magic, self.src, self.dst, 0, self.seq, 0, self.cmd,
                          self.arg) + self.body
        return out + (self.pad if self.pad else b"\0" * (-len(out) % 4))


def decode(raw: bytes) -> Frame:
    if len(raw) < HDR:
        raise ValueError(f"frame too short: {len(raw)} bytes")
    ln, z0, magic, src, dst, z1, seq, z2, cmd, arg = struct.unpack_from("<HBBHHBBBBI", raw, 0)
    if (z0, z1, z2) != (0, 0, 0):
        raise ValueError(f"non-zero reserved bytes: {raw[:16].hex()}")
    n = ln - 8
    if n < 0 or HDR + n > len(raw):
        raise ValueError(f"bad length {ln} for a {len(raw)}-byte frame")
    return Frame(magic, src, dst, seq, cmd, arg, raw[HDR:HDR + n], raw[HDR + n:])


def split(raw: bytes) -> list:
    """One USB read can carry several frames back to back (seen on the Pi 2026-12-06: four 16-byte keepalives in
    one read). Each frame is 8 + len bytes, zero-padded to 4. Returns the frames' raw bytes, in order; bytes after
    the last whole frame (normally none) stay with that frame as padding."""
    out, i = [], 0
    while len(raw) - i >= HDR:
        ln = struct.unpack_from("<H", raw, i)[0]
        size = (ln + 8 + 3) & ~3
        if ln < 8 or i + 8 + ln > len(raw):
            break
        out.append(raw[i:i + size])
        i += size
    if not out:
        return [raw]
    if i < len(raw):
        out[-1] = out[-1] + raw[i:]
    return out
