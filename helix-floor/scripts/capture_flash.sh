#!/bin/bash
# Record the USB traffic of one Helix flash (or of entering update mode / booting), for decoding the Line 6
# Updater's protocol (docs/USB_CAPTURE.md). Passive: it only listens, it never sends anything to the unit.
#
# usage:  helix-floor/scripts/capture_flash.sh <label>        e.g.  capture_flash.sh gk32i
#   1. Quit HX Edit. Run this in Terminal; enter your password (sudo: capture interfaces and the capture itself).
#   2. When it says "Recording", flash in the Line 6 Updater as usual (or power-cycle into update mode, etc.).
#   3. Wait until the unit has rebooted and shows up again, then press Ctrl-C here.
# Output: helix-floor/captures/<date>-<time>_<label>.pcapng (holds a whole firmware image: Line 6 data, never share
# or commit it; git ignores captures/ and *.pcapng).
set -euo pipefail

label="${1:?usage: capture_flash.sh <label>   (e.g. gk32i, gk31, updatemode)}"
here="$(cd "$(dirname "$0")/.." && pwd)"
dir="$here/captures"
out="$dir/$(date +%Y%m%d-%H%M%S)_${label}.pcapng"
dumpcap=/Applications/Wireshark.app/Contents/MacOS/dumpcap
[ -x "$dumpcap" ] || { echo "dumpcap not found at $dumpcap (Wireshark)"; exit 1; }

# every USB controller's capture interface (XHC0, XHC1, ...): which one the Helix is on doesn't matter then
ifs=($(ifconfig -l | tr ' ' '\n' | grep '^XHC' || true))
[ ${#ifs[@]} -gt 0 ] || { echo "no XHC capture interfaces on this Mac"; exit 1; }

if pgrep -f "HX Edit" >/dev/null; then
    echo "HX Edit is running: quit it first (nothing may use the unit's USB during a flash)."
    exit 1
fi

mkdir -p "$dir"
sudo -v

cleanup() {
    for i in "${ifs[@]}"; do sudo ifconfig "$i" down 2>/dev/null || true; done
    if [ -f "$out" ]; then
        sudo chown "$(id -un)" "$out"
        echo
        echo "Saved: $out ($(du -h "$out" | cut -f1))"
    else
        echo "No capture file was written."
    fi
}
trap cleanup EXIT

args=()
for i in "${ifs[@]}"; do
    sudo ifconfig "$i" up
    args+=(-i "$i")
done

echo "Recording on ${ifs[*]} -> $out"
echo "Now flash in the Line 6 Updater. When the unit has rebooted and is back, press Ctrl-C."
sudo "$dumpcap" "${args[@]}" -q -w "$out" || true
