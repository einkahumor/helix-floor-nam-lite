#!/usr/bin/env python3
"""Offline test of pi_settings.py against a stand-in for Fretwire's tool (a script keeping the unit's settings in a
JSON file): what it reads, what it writes, its exit codes. No unit, no USB.

  python flasher/settings_test.py      -> PASS / FAIL
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
st = json.load(open(os.environ["FAKE_STATE"]))
st.setdefault("log", [])
def save(): json.dump(st, open(os.environ["FAKE_STATE"], "w"))
if st.get("mode") != "normal":
    print("Error: no Helix in normal mode on USB", file=sys.stderr); sys.exit(1)
cmd, sid = sys.argv[1], sys.argv[2]
print("2026-12-16T22:42:53Z  INFO fretwire_core::session: session opened", file=sys.stderr)
if cmd == "setting-set":
    st["log"].append([cmd, int(sid), sys.argv[3]])
    if sid not in st.get("stuck", []) and sid in st["v"]:
        st["v"][sid] = int(float(sys.argv[3]))
    save()
else:
    st["log"].append([cmd, int(sid)])
    save()
if sid not in st["v"]:
    print(f"{sid}: no value (the device does not implement it)" if cmd == "setting-get" else f"{sid}: wrote, but the device reports no value back")
else:
    val = st["v"][sid]
    print(f"{sid} = {str(val).lower()}  [bool]" if isinstance(val, bool) else f"{sid} = {val}  [int]  (gloss)")
print("2026-12-16T22:42:53Z  INFO fretwire_core::session: session closed", file=sys.stderr)
'''


def run(state, *args, tool=True):
    d = tempfile.mkdtemp()
    sp = os.path.join(d, "state.json")
    json.dump(state, open(sp, "w"))
    fw = os.path.join(d, "fretwire")
    if tool:
        open(fw, "w").write(FAKE)
        os.chmod(fw, 0o755)
    env = dict(os.environ, FRETWIRE=fw, FAKE_STATE=sp, PI_SETTINGS_SETTLE="0")
    p = subprocess.run([sys.executable, os.path.join(HERE, "pi_settings.py"), *args], capture_output=True,
                       text=True, env=env)
    st = json.load(open(sp))
    return p.returncode, p.stdout, st["v"], [x for x in st.get("log", []) if x[0] == "setting-set"]


def main():
    cases = []

    def case(name, got, want):
        cases.append((name, got, want))

    rc, out, v, w = run({"mode": "normal", "v": {"158": 1, "120": 1}})
    case("stock values: nothing written", (rc, w, v), (0, [], {"158": 1, "120": 1}))
    for hpm, want in ((2, 2), (3, 3), (4, 1), (5, 2), (6, 3), (7, 1), (8, 1), (9, 2), (10, 3), (11, 1), (0, 1), (12, 1)):
        rc, out, v, w = run({"mode": "normal", "v": {"158": hpm, "120": 1}})
        case(f"Headphones Monitor {hpm} -> {want}", (rc, v["158"], v["120"], len(w)), (0, want, 1, 0 if hpm == want else 1))
    for klo in (2, 3, 4, 0):
        rc, out, v, w = run({"mode": "normal", "v": {"158": 2, "120": klo}})
        case(f"Key Listen Output {klo} -> 1, Headphones Monitor 2 stays", (rc, v, w), (0, {"158": 2, "120": 1}, [["setting-set", 120, "1"]]))
    rc, out, v, w = run({"mode": "normal", "v": {"158": 6, "120": 3}})
    case("both reset, Headphones Monitor first", (rc, v, w), (0, {"158": 3, "120": 1}, [["setting-set", 158, "3"], ["setting-set", 120, "1"]]))
    case("the log says old and new", ("was 6 (XLR+Ret 3/4)" in out and "now 3 (XLR)" in out, "now 1 (Phones)" in out), (True, True))
    rc, out, v, w = run({"mode": "normal", "v": {"158": 5, "120": 2}}, "--check")
    case("--check writes nothing", (rc, v, w), (0, {"158": 5, "120": 2}, []))
    case("--check says what it would do", ('would go to 2 (1/4")' in out and "would go to 1 (Phones)" in out), True)
    rc, out, v, w = run({"mode": "normal", "v": {"158": 1, "120": 4}}, "--check", "--after")
    case("--check --after: labelled, writes nothing", (rc, out.startswith("settings after the flash:"), w), (0, True, []))
    rc, out, v, w = run({"mode": "normal", "v": {"158": 9}})
    case("no setting 120 (e.g. stock): left alone, 158 reset", (rc, v, w), (0, {"158": 2}, [["setting-set", 158, "2"]]))
    rc, out, v, w = run({"mode": "normal", "v": {"158": 4, "120": True}})
    case("120 an on / off value (stock): left alone, 158 reset", (rc, v, w, "true [bool]" in out),
         (0, {"158": 1, "120": True}, [["setting-set", 158, "1"]], True))
    rc, out, v, w = run({"mode": "update", "v": {"158": 7, "120": 2}})
    case("unit not in normal mode: exit 2, nothing written", (rc, v, w), (2, {"158": 7, "120": 2}, []))
    rc, out, v, w = run({"mode": "normal", "v": {"158": 7, "120": 2}, "stuck": ["158"]})
    case("a write that doesn't take: exit 1", (rc, v["158"], "NOT reset: Headphones Monitor" in out), (1, 7, True))
    rc, out, v, w = run({"mode": "normal", "v": {"158": 7, "120": 2}}, tool=False)
    case("no Fretwire tool: exit 3", (rc, w), (3, []))
    bad = [c for c in cases if c[1] != c[2]]
    for name, got, want in cases:
        print(f"{'ok ' if got == want else 'BAD'} {name}" + ("" if got == want else f": {got!r} != {want!r}"))
    print(f"settings: {len(cases)} cases PASS" if not bad else f"FAIL {[b[0] for b in bad]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
