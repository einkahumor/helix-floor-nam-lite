#!/bin/bash
# Run a flasher command on the Pi, detached from the SSH session: closing the laptop or losing the
# connection does not stop it. Run by the owner (it uses sudo to stop / start services).
#
#   flasher/pi_run.sh probe --yes
#   flasher/pi_run.sh flash build/<file>.hxf --md5 <first 6 of its MD5>
#   flasher/pi_run.sh --watch            # follow the newest run again (after reconnecting)
#
# For the run it stops the services that use the unit's USB (ToneRelay's hxbridge-usb or Fretwire's fretwire-serve holds interface 0;
# PiPedal streams audio through the unit; every flash so far ran with audio idle) and starts again the ones
# that were running, once the command has finished. Ctrl-C only stops the watching, never the run.
# Output: captures/pi-run-<date>-<time>.out (the frame log is captures/flasher-*.log as usual).
set -u
cd "$(dirname "$0")/.." || exit 1
mkdir -p captures

if [ "${1:-}" = "--watch" ]; then
    out=$(ls -t captures/pi-run-*.out 2>/dev/null | head -1)
    [ -n "$out" ] || { echo "no run yet"; exit 1; }
    pid=$(cat "$out.pid" 2>/dev/null)
    echo "following $out (Ctrl-C stops only the watching)"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then tail -n +1 -f --pid="$pid" "$out"; else cat "$out"; fi
    exit 0
fi
[ $# -ge 1 ] || { sed -n 2,12p "$0"; exit 1; }

if pgrep -f "flasher/cli.py" >/dev/null; then
    echo "A flasher run is already going: flasher/pi_run.sh --watch"
    exit 1
fi

SERVICES=${PI_RUN_SERVICES-"hxbridge-usb fretwire-serve pipedald"}   # PI_RUN_SERVICES="" : stop nothing (offline tests)
stopped=""
for s in $SERVICES; do
    if systemctl is-active --quiet "$s"; then stopped="$stopped $s"; fi
done

out="captures/pi-run-$(date +%Y%m%d-%H%M%S).out"
setsid nohup bash -c '
    stopped="$1"; shift
    if [ -n "$stopped" ]; then
        echo "stopping:$stopped"
        sudo -n systemctl stop $stopped || { echo "could not stop$stopped (sudo); nothing was run"; exit 1; }
        sleep 2
    fi
    ../.venv/bin/python -u flasher/cli.py "$@" < /dev/null
    rc=$?
    if [ -n "$stopped" ]; then
        sleep 5
        echo "starting again:$stopped"
        sudo -n systemctl start $stopped
    fi
    echo "pi_run: finished, exit code $rc ($(date +%H:%M:%S))"
' pi_run "$stopped" "$@" > "$out" 2>&1 < /dev/null &
echo $! > "$out.pid"
echo "running on the Pi: $* (output $out)"
echo "Ctrl-C stops only the watching; follow it again with: flasher/pi_run.sh --watch"
sleep 1
tail -n +1 -f --pid="$(cat "$out.pid")" "$out"
