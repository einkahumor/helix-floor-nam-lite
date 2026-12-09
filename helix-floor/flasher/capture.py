"""Read the vendor-interface frames out of a recording made with scripts/capture_flash.sh (macOS XHC capture).

load(path) -> list of (time_s, direction, raw_bytes), direction 'out' (host -> unit) or 'in'. Only completed
transfers with data on endpoints 0x01 / 0x81. The result is cached next to the recording as <name>.frames.pkl
(it holds firmware data like the recording itself: captures/ is git-ignored, never share it).
"""
import os
import pickle
import subprocess

TSHARK = "/Applications/Wireshark.app/Contents/MacOS/tshark"
FILTER = ("usb.darwin.request_type==1 && usb.darwin.io_len>0 && "
          "(usb.darwin.endpoint_address==0x01 || usb.darwin.endpoint_address==0x81)")


def load(path):
    cache = path + ".frames.pkl"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(path):
        with open(cache, "rb") as f:
            return pickle.load(f)
    p = subprocess.run([TSHARK, "-r", path, "-Y", FILTER, "-T", "fields", "-e", "frame.time_relative",
                        "-e", "usb.darwin.endpoint_address", "-e", "usb.capdata"],
                       capture_output=True, text=True, check=True)
    frames = []
    for line in p.stdout.splitlines():
        t, ep, data = line.split("\t")
        if not data:
            continue
        frames.append((float(t), "out" if ep == "0x01" else "in", bytes.fromhex(data.replace(":", ""))))
    with open(cache, "wb") as f:
        pickle.dump(frames, f, protocol=pickle.HIGHEST_PROTOCOL)
    return frames
