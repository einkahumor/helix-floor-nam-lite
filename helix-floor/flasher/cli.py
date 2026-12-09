"""Helix Floor flasher, command line (docs/PI_FLASHER.md).

usage (from helix-floor/):
  ../.venv/bin/python flasher/cli.py check <file.hxf>    offline: check the file, print MD5 and entries
  ../.venv/bin/python flasher/cli.py plan  <file.hxf>    offline: the same plus the message count
  ../.venv/bin/python flasher/cli.py probe               test step 3: open the channel, ask the version, close.
                                                         Writes nothing. Asks before it touches the unit.
  ../.venv/bin/python flasher/cli.py probe --setup       test step 4: as probe, then the Updater's second session
                                                         up to its three setup commands, then close. Writes nothing.
  ../.venv/bin/python flasher/cli.py probe --gather <file.hxf>
                                                         test step 5: as --setup, then the 16 entry queries
                                                         ('Gathering Information'), then close. Writes nothing.

  ../.venv/bin/python flasher/cli.py flash <file.hxf>    test step 6 onward: a real flash (the owner runs it). Asks
                                                         for the first 6 characters of the file's MD5 first.
Instead of answering at the prompt: `--yes` for the probes, `--md5 <first 6 characters>` for flash.
Each run that touches the unit writes a log of every frame to captures/flasher-<date>-<time>-<cmd>.log.
"""
import glob
import hashlib
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hxf_plan  # noqa: E402
import session  # noqa: E402

ROOT = os.path.dirname(HERE)
BLOCKERS = ["HX Edit", "Line 6 Updater"]
STOCK_MD5 = "805caa03e8a30fd6ff7892f32ed5a9f4"


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def build_log_for(m):
    """Build logs in build/ that name this MD5 (our builds end with 'Personal build. MD5 <md5>')."""
    return [os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "build", "*.log"))
            if m in open(p, errors="replace").read()]


def cmd_check(path, show_plan=False):
    try:
        data, entries = hxf_plan.load(path)
    except hxf_plan.HxfError as e:
        print(f"REFUSED: {e}")
        return 1
    m = md5(path)
    logs = build_log_for(m)
    stock = m == STOCK_MD5
    print(f"{os.path.basename(path)}")
    print(f"  MD5 {m}  " + ("(stock 3.80.0)" if stock else f"(build log: {', '.join(logs)})" if logs
                             else "(not found in any build log)"))
    print(f"  L6IA {len(data):,} bytes, {len(entries)} entries, types {sorted({e['type'] for e in entries})}: "
          f"checks OK (sums, CRCs, no boot-image entry)")
    if show_plan:
        print(f"  plan: {len(hxf_plan.plan(data, entries))} messages")
    return 0


LINUX_BLOCKERS = ["hxbridge-usb", "floor-session", "floor-editor", "tonepush"]   # programs that open interface 0


def helix_audio_streaming():
    """Linux: is any audio stream on the unit's sound card running (PiPedal, JACK, PipeWire...)? Every flash so
    far ran with the unit's audio idle, so the flasher keeps it that way. Reads /proc/asound only."""
    try:
        cards = open("/proc/asound/cards").read().splitlines()
    except OSError:
        return False
    for line in cards:
        parts = line.split()
        if len(parts) > 1 and parts[0].isdigit() and "HELIX" in line.upper():
            for st in glob.glob(f"/proc/asound/card{parts[0]}/pcm*/sub*/status"):
                if "RUNNING" in open(st).read():
                    return True
    return False


def blockers_running():
    if sys.platform == "darwin":
        return [b for b in BLOCKERS if subprocess.run(["pgrep", "-f", b], capture_output=True).returncode == 0]
    found = [b for b in LINUX_BLOCKERS if subprocess.run(["pgrep", "-x", b], capture_output=True).returncode == 0]
    if helix_audio_streaming():
        found.append("the audio streaming through the unit (PiPedal / JACK / PipeWire)")
    if not found:
        import transport
        holder = transport.interface_holder()
        if holder:
            found.append(f"a program holding interface 0 (driver '{holder}')")
    return found


PRE_ANSWER = {"yes": False, "md5": None}         # --yes / --md5 <first 6>: the answer given on the command line


def ask(question):
    if PRE_ANSWER["yes"]:
        print(f"{question} yes (given with --yes)")
        return True
    try:
        return input(f"{question} Type yes to continue: ").strip().lower() == "yes"
    except EOFError:
        return False


def cmd_probe(mode="version", hxf_path=None):
    """mode: version (step 3), setup (step 4), gather (step 5, needs the .hxf for the expected entry types)."""
    running = blockers_running()
    if running:
        print(f"Quit {', '.join(running)} first: nothing else may use the unit's USB."
              + ("" if sys.platform == "darwin" else " (flasher/pi_run.sh stops and restarts them for you.)"))
        return 1
    steps = None
    if mode == "gather":
        try:
            data, entries = hxf_plan.load(hxf_path)
        except hxf_plan.HxfError as e:
            print(f"REFUSED: {e}")
            return 1
        steps = session.expected_replies(hxf_plan.plan(data, entries), entries)
    if mode == "version":
        print("probe: opens the unit's update channel, asks its version, closes the channel.")
        print("       This is what the Line 6 Updater does first; nothing is written.")
    else:
        print(f"probe --{mode}: the Updater's first contact (version), then its second session: two opening")
        print("       exchanges and the three setup commands aa000001 / aa000003 / aa000002 (they start an update")
        print("       on the unit; step 4)" + (", then the 16 entry queries ('Gathering Information', ~4 min)"
                                               if mode == "gather" else "") + ", then close.")
        print("       Nothing is written. The unit will then show 'Update failed, please reboot': power-cycle it.")
    if not ask("Unit connected and powered on (normal or update mode)?"):
        print("Not started.")
        return 1
    import transport                                   # only here: offline commands don't need pyusb
    log = os.path.join(ROOT, "captures", time.strftime(f"flasher-%Y%m%d-%H%M%S-{mode}.log"))
    os.makedirs(os.path.dirname(log), exist_ok=True)
    link = None
    try:
        link = transport.UsbLink(log)
        s = session.Session(link, log=lambda m: print("   ", m))
        if mode == "setup":
            got, closed = s.setup_probe()
        elif mode == "gather":
            waits, closed = s.gather_probe(steps)
        else:
            v = s.probe()
    except (session.Stop, transport.LinkError) as e:
        print(f"STOPPED: {e}  (nothing more was sent; power-cycle the unit)")
        return 1
    finally:
        if link is not None:
            link.close()
        print(f"log: {log}")
    if mode == "setup":
        print("OK: the unit answered the version, the opening exchanges and all three setup commands as recorded")
        for m, g in zip(session.SETUP, got):
            print(f"    {m.hex()} -> {g.hex()}")
    if mode == "gather":
        print("OK: all 16 entry queries answered as recorded; closed before anything was written")
        print("    waits (s): " + ", ".join(f"{i}: {w:.1f}" for i, w in waits))
    if mode != "version":
        print("    channel closed" + ("" if closed else " (but the unit didn't answer the close)"))
        print("    Now power-cycle the unit and check it boots and plays normally.")
        return 0
    model = v[9:12].decode("ascii", "replace")
    note = "" if v == session.VERSION_REPLY else f" (byte 2 = {v[2]:#04x}; accepted, meaning unknown)"
    print(f"OK: the unit answered as recorded: model {model}{note}")
    print(f"    reply {v.hex()}")
    return 0


def cmd_flash(path):
    """Test step 6 onward: a real flash, run by the owner. Same sequence as the Line 6 Updater."""
    running = blockers_running()
    if running:
        print(f"Quit {', '.join(running)} first: nothing else may use the unit's USB."
              + ("" if sys.platform == "darwin" else " (flasher/pi_run.sh stops and restarts them for you.)"))
        return 1
    try:
        data, entries = hxf_plan.load(path)
    except hxf_plan.HxfError as e:
        print(f"REFUSED: {e}")
        return 1
    m = md5(path)
    logs = build_log_for(m)
    what = "stock 3.80.0" if m == STOCK_MD5 else (f"build log {', '.join(logs)}" if logs else "NOT in any build log")
    steps = session.expected_replies(hxf_plan.plan(data, entries), entries)
    nparts = sum(1 for s in steps if " part " in s[0])
    print(f"flash: {os.path.basename(path)}")
    print(f"       MD5 {m} ({what})")
    print(f"       {len(entries)} entries, {nparts} parts, {len(data):,} bytes; about " + ("40" if sys.platform == "darwin" else "20") + " minutes")
    print("       The same sequence as the Line 6 Updater: version, setup, 'Gathering Information' (~4 min),")
    print("       then every entry, then the restart. " + ("Keep the laptop connected and awake until it says done."
          if sys.platform == "darwin" else "Started with pi_run.sh it keeps going if the SSH connection drops."))
    print("       Before installing other firmware: Headphones Monitor back to 1..3.")
    print("       Recovery if it stops or the unit doesn't boot: footswitches 6 + 12 at power-on, then the")
    print("       Line 6 Updater in Offline Mode with a known-good build (stock or the last build that passed)"
          + ("." if sys.platform == "darwin" else ", USB cable moved to the Mac."))
    if not logs and m != STOCK_MD5:
        print("REFUSED: this file isn't stock and no build log names its MD5.")
        return 1
    if PRE_ANSWER["md5"] is not None:
        typed = PRE_ANSWER["md5"].lower()
        print(f"MD5 confirmation given with --md5: {typed}")
    else:
        try:
            typed = input(f"To flash this file, type the first 6 characters of its MD5 ({m[:2]}....): ").strip().lower()
        except EOFError:
            typed = ""
    if typed != m[:6]:
        print("Not started.")
        return 1
    import transport
    if sys.platform == "darwin":                       # keep the Mac from sleeping while this process runs
        subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
    log = os.path.join(ROOT, "captures", time.strftime("flasher-%Y%m%d-%H%M%S-flash.log"))
    link, s = None, None
    t0 = time.time()
    state = {"entry": None, "next": 0.0}

    def progress(done, total, label):
        now = time.time()
        if label.startswith("entry ") and " begin" in label:
            print(f"    {label} ({time.strftime('%H:%M:%S')})", flush=True)
        if now >= state["next"] or label == "done":
            state["next"] = now + 15
            pct = 100.0 * done / total
            print(f"    {pct:5.1f} %  {label}  ({(now - t0) / 60:.1f} min)", flush=True)

    try:
        link = transport.UsbLink(log, brief=True)
        s = session.Session(link, log=lambda msg: print("   ", msg))
        s.flash(steps, first_contact=True, progress=progress)
    except (session.Stop, transport.LinkError) as e:
        where = getattr(s, "where", "connect") if s else "connect"
        writing = getattr(s, "writing", False) if s else False
        print(f"STOPPED at '{where}': {e}")
        print("    Nothing more was sent after that point.")
        if writing:
            print("    Writing HAD started: the unit's firmware is incomplete. Power-cycle with footswitches 6 + 12")
            print("    held (update mode) and flash a known-good build with the Line 6 Updater in Offline Mode.")
        else:
            print("    Writing had NOT started: power-cycle the unit; it should boot normally.")
        return 1
    except KeyboardInterrupt:
        writing = getattr(s, "writing", False) if s else False
        print("\nInterrupted." + (" Writing HAD started: recovery as above (footswitches 6 + 12, Updater)."
                                   if writing else " Writing had not started: power-cycle the unit."))
        return 1
    finally:
        if link is not None:
            link.close()
        print(f"log: {log}")
    print(f"All {len(steps)} steps answered as expected; restart sent ({(time.time() - t0) / 60:.1f} min).")
    print("Waiting for the unit to restart and come back (up to 3 minutes)...", flush=True)
    gone = False
    end = time.time() + 180
    while time.time() < end:
        here = transport.present()
        if not here:
            gone = True
        elif gone:
            break
        time.sleep(2)
    else:
        print("The unit did not " + ("come back" if gone else "drop off USB") + " within 3 minutes: check its"
              " screen. If it doesn't boot: footswitches 6 + 12 and the Line 6 Updater.")
        return 1
    time.sleep(10)                                     # let it finish starting before talking to it
    link = None
    try:
        link = transport.UsbLink(log)
        v = session.Session(link, log=lambda msg: print("   ", msg)).probe()
        print(f"OK: the unit is back and answers (model {v[9:12].decode('ascii', 'replace')}). Check it plays normally.")
    except (session.Stop, transport.LinkError) as e:
        print(f"The unit is back on USB but the version check didn't pass ({e}); check its screen.")
    finally:
        if link is not None:
            link.close()
    return 0


def main(argv):
    argv = list(argv)
    if "--yes" in argv:
        argv.remove("--yes")
        PRE_ANSWER["yes"] = True
    if "--md5" in argv:
        k = argv.index("--md5")
        if k + 1 >= len(argv):
            print("--md5 needs the first 6 characters of the file's MD5")
            return 2
        PRE_ANSWER["md5"] = argv[k + 1]
        del argv[k:k + 2]
    if argv[:1] == ["check"] and len(argv) == 2:
        return cmd_check(argv[1])
    if argv[:1] == ["plan"] and len(argv) == 2:
        return cmd_check(argv[1], show_plan=True)
    if argv == ["probe"]:
        return cmd_probe()
    if argv == ["probe", "--setup"]:
        return cmd_probe("setup")
    if argv[:2] == ["probe", "--gather"] and len(argv) == 3:
        return cmd_probe("gather", argv[2])
    if argv[:1] == ["flash"] and len(argv) == 2:
        return cmd_flash(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
