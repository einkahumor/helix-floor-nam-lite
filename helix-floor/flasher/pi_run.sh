#!/bin/bash
# Run a flasher command on the Pi, detached from the SSH session: closing the laptop or losing the
# connection does not stop it. Run by the owner (it uses sudo to stop / start services).
#
#   flasher/pi_run.sh probe --yes
#   flasher/pi_run.sh flash build/<file>.hxf --md5 <first 6 of its MD5>
#   flasher/pi_run.sh settings [--check] # only the settings step below (--check: read, write nothing)
#   flasher/pi_run.sh --watch            # follow the newest run again (after reconnecting)
#
# Before `flash`, flasher/pi_settings.py puts Headphones Monitor back to 1..3 and Key Listen Output back to Phones
# (through Fretwire's tool, as HX Edit would; the flash itself is unchanged) and stops if a write doesn't take; a unit
# already in update mode is flashed without it. After a good flash it reads both again. PI_RUN_SETTINGS=0 skips it.
# After a good flash it then runs the unit checks' suite R (read-only: nothing pressed or written; ~/floor-ce/unit_check.py,
# UNIT_CHECK=... elsewhere), expecting the tag from the file name (Helix_Floor_<feature>_<TAG>.hxf; stock
# 3.80.0, by its MD5, or a name without a tag skips them: they need the build's screen mirror and peek); the report goes to
# captures/checks-<date>-<time>/. A failed check is reported but doesn't change the exit code. PI_RUN_CHECKS=0 skips it.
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
[ $# -ge 1 ] || { sed -n 2,16p "$0"; exit 1; }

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
    if [ "$1" = "settings" ]; then
        shift
        ../.venv/bin/python -u flasher/pi_settings.py "$@" < /dev/null
        rc=$?
    else
        go=1
        if [ "$1" = "flash" ] && [ "${PI_RUN_SETTINGS:-1}" != "0" ]; then
            ../.venv/bin/python -u flasher/pi_settings.py < /dev/null
            src=$?
            case $src in
                0) ;;
                2) echo "settings: not reset (the unit is not in normal mode); the flash goes on" ;;
                *) echo "settings: not reset (exit $src): nothing was flashed (PI_RUN_SETTINGS=0 flashes without it)"
                   go=0; rc=$src ;;
            esac
        fi
        if [ $go = 1 ]; then
            ../.venv/bin/python -u flasher/cli.py "$@" < /dev/null
            rc=$?
            if [ $rc = 0 ] && [ "$1" = "flash" ] && [ "${PI_RUN_SETTINGS:-1}" != "0" ]; then
                ../.venv/bin/python -u flasher/pi_settings.py --check --after < /dev/null
            fi
            if [ $rc = 0 ] && [ "$1" = "flash" ] && [ "${PI_RUN_CHECKS:-1}" != "0" ]; then
                uc="${UNIT_CHECK:-$HOME/floor-ce/unit_check.py}"
                ucpy="$(dirname "$uc")/.venv/bin/python"
                tag=$(basename "$2" .hxf | sed -n "s/^Helix_Floor_.*_\([A-Za-z0-9]*\)$/\1/p")
                stock=$(sed -n "s/^STOCK_MD5 = \"\([0-9a-f]*\)\".*/\1/p" flasher/cli.py)
                if [ -n "$stock" ] && [ "$(md5sum < "$2" | cut -c1-32)" = "$stock" ]; then
                    echo "unit checks: skipped (stock 3.80.0: the checks need the screen mirror and peek of an HX Unbound build)"
                elif [ -z "$tag" ]; then
                    echo "unit checks: skipped (no tag in the file name: Helix_Floor_<feature>_<TAG>.hxf)"
                elif [ -f "$uc" ] && [ -x "$ucpy" ]; then
                    ucout="$PWD/captures/checks-$(date +%Y%m%d-%H%M%S)"
                    echo "unit checks: suite R (read-only), expecting tag $tag; report $ucout/report.md"
                    sleep 10
                    UNIT_CHECK_SERVICES="" "$ucpy" -u "$uc" run --suite R --expect-tag "$tag" --out "$ucout" < /dev/null
                    case $? in
                        0) echo "unit checks: PASSED (suite R)" ;;
                        2) echo "unit checks: the unit did not answer" ;;
                        *) echo "unit checks: FAILED (suite R): see $ucout/report.md" ;;
                    esac
                else
                    echo "unit checks: skipped ($uc or its .venv not found)"
                fi
            fi
        fi
    fi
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
