#!/usr/bin/env python3
"""Before a flash from the Pi: put the global settings that only our builds know back to stock values (owner,
2026-12-16: "make the flasher on the Pi change Phones Listen setting to 1-3"; docs/PI_FLASHER.md, "Settings before
a flash"). pi_run.sh runs it for `flash` with the Pi's services already stopped, and after the flash once more with
--check to show what the new firmware reads.

- Headphones Monitor, setting 158 (phonesSelect): stock 1 Multi, 2 1/4", 3 XLR. The phones builds add 4..7
  (+ Return 3/4) and 8..11 (+ Digital In), which stock and other builds don't know. 4..11 go back to the stock
  value with the same main output (Multi, 1/4", XLR); Return 3/4 alone and Digital In alone, and any other value
  outside 1..3, go to 1 Multi.
- Key Listen Output, setting 120: 1 Phones .. 4 in the Key Listen Output builds; in stock an unused setting whose
  default is 1. Anything but 1 goes to 1.

Only through Fretwire's command-line tool on the Pi (`fretwire setting-get` / `setting-set`: the setting messages
HX Edit sends, op 24 / 25), never through the flasher's update channel. Nothing else is written.

  pi_settings.py           read both, reset what needs it, read back
  pi_settings.py --check   read both and say what a reset would change; writes nothing
                           (--after: the same, labelled as the read after a flash)

Exit: 0 done (or nothing to do); 1 a write didn't take (don't flash); 2 the unit doesn't answer in normal mode
(not connected, or already in update mode): nothing changed; 3 Fretwire's tool not found. FRETWIRE overrides the
tool's path.
"""
import os
import re
import subprocess
import sys
import time

FRETWIRE = os.environ.get("FRETWIRE", os.path.expanduser("~/fretwire/target/release/fretwire"))
HPM, KLO = 158, 120
NAMES = {HPM: "Headphones Monitor", KLO: "Key Listen Output"}
HPM_NAMES = {1: "Multi", 2: '1/4"', 3: "XLR", 4: "Multi+Ret 3/4", 5: '1/4"+Ret 3/4', 6: "XLR+Ret 3/4",
             7: "Return 3/4", 8: "Multi+Digital In", 9: '1/4"+Digital In', 10: "XLR+Digital In", 11: "Digital In"}
HPM_STOCK = {4: 1, 5: 2, 6: 3, 7: 1, 8: 1, 9: 2, 10: 3, 11: 1}      # the same main output; Return / Digital alone -> Multi
KLO_NAMES = {1: "Phones", 2: 'Phones + 1/4"', 3: "Phones + XLR", 4: "Phones + Digital"}
TIMEOUT = 30
SETTLE = float(os.environ.get("PI_SETTINGS_SETTLE", "5"))   # seconds after a write, before the flash restarts the unit
LINE = re.compile(r"^(\d+) = (\S+)\s+\[(\w+)\]", re.M)
NO_VALUE = re.compile(r"^(\d+): no value", re.M)


class Unreachable(Exception):
    pass


def target(sid, value):
    """The stock value a setting goes to before a flash, or None when it can stay (also a value that isn't a whole
    number, e.g. stock's own on / off for 120: only our builds give these settings numbers)."""
    if not isinstance(value, int):
        return None
    if sid == HPM:
        return None if 1 <= value <= 3 else HPM_STOCK.get(value, 1)
    if sid == KLO:
        return None if value == 1 else 1
    raise ValueError(sid)


def label(sid, value):
    if value is None:
        return "no value"
    if not isinstance(value, int):
        return str(value)
    n = (HPM_NAMES if sid == HPM else KLO_NAMES).get(value)
    return f"{value} ({n})" if n else f"{value}"


def run(*args):
    try:
        p = subprocess.run([FRETWIRE, *args], capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Unreachable(f"fretwire {' '.join(args)}: no answer in {TIMEOUT} s")
    return p.returncode, p.stdout + p.stderr


def parse(sid, out):
    """-> the setting's value: an int, its text with the type for any other kind ('true [bool]'), None for 'no
    value'; raises Unreachable when the output names neither."""
    for m in LINE.finditer(out):
        if int(m.group(1)) == sid:
            if m.group(3) == "int" and re.fullmatch(r"-?\d+", m.group(2)):
                return int(m.group(2))
            return f"{m.group(2)} [{m.group(3)}]"
    for m in NO_VALUE.finditer(out):
        if int(m.group(1)) == sid:
            return None
    raise Unreachable(out.strip().splitlines()[-1] if out.strip() else "no output")


def read(sid):
    rc, out = run("setting-get", str(sid))
    if rc != 0:
        raise Unreachable(out.strip().splitlines()[-1] if out.strip() else f"exit {rc}")
    return parse(sid, out)


def write(sid, value):
    rc, out = run("setting-set", str(sid), str(value))
    if rc != 0:
        return None, out.strip().splitlines()[-1] if out.strip() else f"exit {rc}"
    try:
        return parse(sid, out), None
    except Unreachable as e:
        return None, str(e)


def main(argv):
    check = "--check" in argv
    after = "--after" in argv
    if not os.access(FRETWIRE, os.X_OK):
        print(f"settings: Fretwire's tool not found at {FRETWIRE} (FRETWIRE=... sets it)")
        return 3
    head = "settings after the flash" if after else "settings"
    try:
        now = {sid: read(sid) for sid in (HPM, KLO)}
    except Unreachable as e:
        print(f"{head}: the unit doesn't answer in normal mode ({e}); nothing changed")
        return 2
    todo = {sid: target(sid, v) for sid, v in now.items()}
    for sid, v in now.items():
        t = todo[sid]
        what = "stock, stays" if t is None else (f"would go to {label(sid, t)}" if check else f"-> {label(sid, t)}")
        print(f"{head}: {NAMES[sid]} (setting {sid}) = {label(sid, v)}: {what}")
    if check or all(t is None for t in todo.values()):
        return 0
    bad = []
    for sid, t in todo.items():
        if t is None:
            continue
        got, err = write(sid, t)
        if got != t:
            bad.append(sid)
            print(f"{head}: {NAMES[sid]}: wrote {t}, reads back {label(sid, got)}" + (f" ({err})" if err else ""))
        else:
            print(f"{head}: {NAMES[sid]} now {label(sid, got)} (was {label(sid, now[sid])}; set it again on the new "
                  "build if you want it)")
    if bad:
        print(f"{head}: NOT reset: {', '.join(NAMES[s] for s in bad)}; don't flash before it is 1..3 / Phones")
        return 1
    time.sleep(SETTLE)                   # let the unit store them before the flash restarts it
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
