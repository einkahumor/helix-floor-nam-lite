#!/bin/bash
# Copy the flasher to the Pi (same layout as here: ~/helix-floor-nam-lite/helix-floor), plus the build logs
# (the flasher only flashes stock or a file whose MD5 a build log names). Run on the Mac.
#
#   flasher/pi_sync.sh                         code + build logs only
#   flasher/pi_sync.sh build/<file>.hxf ...    also these firmware files, into the Pi's build/ (owner's call)
#
# Never copies recordings (captures/ hold firmware) or anything else. PI=user@host overrides the target.
set -eu
cd "$(dirname "$0")/.."
PI=${PI:-user@pi.local}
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
