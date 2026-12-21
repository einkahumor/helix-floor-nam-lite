#!/bin/bash
# Copy the flasher to the Pi (same layout as here: ~/helix-floor-nam-lite/helix-floor), plus the build logs
# (the flasher only flashes stock or a file whose MD5 a build log names). Run on the Mac.
#
#   flasher/pi_sync.sh                         code + build logs only
#   flasher/pi_sync.sh build/<file>.hxf ...    also these firmware files, into the Pi's build/ (owner's call)
#
# Never copies recordings (captures/ hold firmware) or anything else. PI=user@host overrides the target
# (default user@pi.local, else the Tailscale name user@pi).
set -eu
cd "$(dirname "$0")/.."
# Which host: PI if set; else the studio name pi.local if it answers, else the Tailscale name pi
# (MagicDNS), so the same command works at the studio and from away. One SSH connection is shared by every copy
# below (a relayed Tailscale link costs a handshake per ssh/rsync otherwise).
pi_up() { ssh -o BatchMode=yes -o ConnectTimeout=6 "$1" true 2>/dev/null; }
if [ -z "${PI:-}" ]; then
    for h in user@pi.local user@pi; do
        if pi_up "$h"; then PI=$h; break; fi
    done
    [ -n "${PI:-}" ] || { echo "Pi not reachable as pi.local or pi (Tailscale); set PI=[user@]host" >&2; exit 1; }
fi
CM=$(mktemp -d "${TMPDIR:-/tmp}/pi_sync.XXXXXX")
trap 'ssh -o ControlPath="$CM/c" -O exit "$PI" 2>/dev/null; rm -rf "$CM"' EXIT
ssh() { command ssh -o ControlMaster=auto -o ControlPath="$CM/c" -o ControlPersist=60 "$@"; }
export RSYNC_RSH="ssh -o ControlMaster=auto -o ControlPath=$CM/c -o ControlPersist=60"
echo "Pi: $PI"
DEST=helix-floor-nam-lite/helix-floor
ssh "$PI" "mkdir -p $DEST/flasher $DEST/floor $DEST/build $DEST/captures helix-floor-nam-lite/tools"
rsync -t flasher/*.py flasher/pi_run.sh "$PI:$DEST/flasher/"
rsync -t floor/upstream.py "$PI:$DEST/floor/"                       # where hxf_plan finds the tools
rsync -t ../tools/hxf.py ../tools/l6ia.py "$PI:helix-floor-nam-lite/tools/"   # .hxf / L6IA parsing (upstream code)
rsync -t build/*.log "$PI:$DEST/build/"
for f in "$@"; do
    case "$f" in
        *.hxf) rsync -t --progress "$f" "$PI:$DEST/build/" ;;
        *) echo "skipped $f (only .hxf files)";;
    esac
done
ssh "$PI" "cd $DEST && chmod +x flasher/pi_run.sh && ls build/*.hxf 2>/dev/null | xargs -r md5sum"
echo "synced to $PI:$DEST"
