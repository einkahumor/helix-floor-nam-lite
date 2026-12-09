"""Offline tests of the flasher against recorded Line 6 Updater flashes (docs/PI_FLASHER.md, steps 0..2).

usage (from helix-floor/):
  ../.venv/bin/python flasher/replay_test.py frames <capture.pcapng> [...]
      step 1: every recorded frame decodes and re-encodes byte-for-byte
  ../.venv/bin/python flasher/replay_test.py plan <capture.pcapng> <file.hxf> [<capture> <hxf> ...]
      step 0: the host messages reassembled from the recording, from the first setup command on, equal the plan
  ../.venv/bin/python flasher/replay_test.py session <capture.pcapng> <file.hxf> [...]
      step 2: the session against a simulated unit answering with the recorded replies (rules, stop rules)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capture  # noqa: E402
import frames  # noqa: E402
import hxf_plan  # noqa: E402
import session  # noqa: E402
import sim  # noqa: E402

UNIT_CHANNEL = 0x03ef


def host_messages(fr):
    """Reassemble the host's messages on the unit's primary channel: a part message (aa000007) spans frames up to
    its stated length; every other message is one frame's body."""
    msgs, cur, want = [], None, 0
    for t, d, raw in fr:
        if d != "out":
            continue
        f = frames.decode(raw)
        if f.dst != UNIT_CHANNEL or f.cmd not in (frames.CMD_DATA, frames.CMD_DATA_C) or not f.body:
            continue
        if cur is None:
            if f.body[:4] == b"\xaa\0\0\x07" and len(f.body) >= 20:
                want = 20 + 4 * int.from_bytes(f.body[16:20], "little")
                cur = bytearray()
            else:
                msgs.append((t, f.body))
                continue
        cur += f.body
        if len(cur) >= want:
            msgs.append((t, bytes(cur)))
            cur = None
    return msgs


def test_plan(path, hxf_path):
    data, entries = hxf_plan.load(hxf_path)
    want = hxf_plan.plan(data, entries)
    got = host_messages(capture.load(path))
    first = next((i for i, (t, m) in enumerate(got) if m == hxf_plan.SETUP[0]), None)
    if first is None:
        print(f"{os.path.basename(path)}: no setup command found")
        return False
    got = got[first:]
    end = next((i for i, (t, m) in enumerate(got) if m == hxf_plan.RESTART), None)
    if end is not None and end + 1 < len(got):     # after the restart: the Updater reconnecting, not the flash
        print(f"  after the restart ({got[end][0]:.1f} s): {len(got) - end - 1} message(s) of the reconnect, "
              f"first {got[end + 1][1][:12].hex()} at {got[end + 1][0]:.1f} s")
        got = got[:end + 1]
    bad = 0
    for i, ((label, w), (t, g)) in enumerate(zip(want, got)):
        if w != g:
            bad += 1
            if bad <= 5:
                print(f"  #{i} {label} at {t:.1f} s differs: plan {w[:24].hex()} ({len(w)} B), "
                      f"recorded {g[:24].hex()} ({len(g)} B)")
    if len(want) != len(got):
        print(f"  plan has {len(want)} messages, recording {len(got)} from the first setup command on")
        extra = got[len(want):] if len(got) > len(want) else []
        for t, g in extra[:5]:
            print(f"    extra at {t:.1f} s: {g[:24].hex()} ({len(g)} B)")
        bad += 1
    print(f"{os.path.basename(path)} vs {os.path.basename(hxf_path)}: {min(len(want), len(got))} messages "
          f"compared, {bad} differences")
    return bad == 0


def recorded_replies(fr):
    """The unit's data replies from the flash session (the channel opening that precedes the pre-setup message)."""
    start, last_open = None, None
    for i, (t, d, raw) in enumerate(fr):
        f = frames.decode(raw)
        if d == "out" and f.cmd == frames.CMD_OPEN and f.magic == 0x28:
            last_open = i
        if d == "out" and f.body == session.PRE[0][0]:
            start = last_open
            break
    return [frames.decode(raw).body for t, d, raw in fr[start:]
            if d == "in" and frames.decode(raw).cmd in (frames.CMD_DATA, frames.CMD_DATA_C)
            and frames.decode(raw).body]


def recorded_waits(fr):
    """How long the unit took to answer each long command in the recording, in order:
    {4: [...], 5: [...], 9: [...]} (entry query, entry begin, entry end)."""
    waits, pending = {4: [], 5: [], 9: []}, None
    for t, d, raw in fr:
        f = frames.decode(raw)
        if f.cmd not in (frames.CMD_DATA, frames.CMD_DATA_C) or not f.body:
            continue
        if d == "out" and f.body[:3] == b"\xaa\0\0" and f.body[3] in waits:
            pending = (f.body[3], t)
        elif d == "in" and pending:
            waits[pending[0]].append(t - pending[1])
            pending = None
    return waits


def test_session(path, hxf_path):
    """Step 2: run the session against a simulated unit that answers with the recorded replies; check the
    messages, the Updater's frame rules, and the stop rules with injected faults."""
    data, entries = hxf_plan.load(hxf_path)
    plan = hxf_plan.plan(data, entries)
    steps = session.expected_replies(plan, entries)
    fr = capture.load(path)
    replies = recorded_replies(fr)
    rec_waits = recorded_waits(fr)
    queries = [label for label, _, _, _ in steps if label.startswith("query entry ")]

    class Busy:
        """The unit's recorded wait for each long command, in order (entry queries are keyed by entry, since the
        first-contact / probe runs repeat none of them)."""
        def __init__(self):
            self.q = {n: list(w) for n, w in rec_waits.items()}

        def __call__(self, m):
            n = m[3] if m[:3] == b"\xaa\0\0" else None
            if n == 4:
                return rec_waits[4][int.from_bytes(m[4:8], "little")]
            if n in (5, 9) and self.q[n]:
                return self.q[n].pop(0)
            return 0.001



    name = os.path.basename(path)
    ok = True

    def check(cond, what):
        nonlocal ok
        print(f"  {'ok ' if cond else 'BAD'} {what}")
        ok = ok and cond

    # the whole flash
    unit = sim.SimUnit(replies, Busy())
    s = session.Session(unit, log=lambda *a: None)
    try:
        done = s.flash(steps)
        err = None
    except session.Stop as e:
        done, err = False, e
    print(f"{name}: full flash, simulated {unit.t / 60:.1f} min")
    check(done and err is None, f"completes{'' if err is None else ': ' + str(err)}")
    longest = {n: max(w) for n, w in rec_waits.items()}
    tmo = {n: min(t for label, m, e, t in steps if m[3] == n) for n in (4, 5, 9)}
    check(all(tmo[n] >= 3 * longest[n] for n in tmo),
          "timeouts at least 3x the Updater's longest recorded waits: " +
          ", ".join(f"aa00000{n} {longest[n]:.0f} s -> {tmo[n]:.0f} s" for n in (4, 5, 9)))
    want = [m for m, _ in session.PRE] + [m for _, m in plan]
    check(unit.messages == want, f"the unit received exactly the plan's {len(want)} messages")
    check(not unit.violations, f"no rule violations ({len(unit.violations)}: {unit.violations[:3]})")
    std = all(sp[:-1] == [496, 16] * (len(sp) // 2) and 0 < sp[-1] <= 496 for sp in unit.part_splits)
    check(std, f"all {len(unit.part_splits)} parts cut 496 / 16 like the Updater")
    # The Updater: bare acknowledgements for ~98.5% of the unit's data frames (stock: 5,517 for 5,599; replies
    # arriving close together share one), merged (cmd 0x0c) 45 times in 359,000 frames.
    acks = unit.host_cmds.get(frames.CMD_ACK, 0)
    check(unit.host_cmds.get(frames.CMD_DATA_C, 0) == 0 and acks >= 0.98 * unit.data_frames_to_host,
          f"bare acknowledgements for {acks} of {unit.data_frames_to_host} replies (the Updater ~98.5%), "
          f"none merged")

    # the probe: byte-identical to the Updater's first contact (recorded in the boot recordings)
    u2 = sim.SimUnit([session.VERSION_REPLY], Busy())
    sent = []
    orig = u2.send
    u2.send = lambda raw: (sent.append(raw), orig(raw))
    v = session.Session(u2, log=lambda *a: None).probe()
    check(v == session.VERSION_REPLY and u2.messages == [session.VERSION_QUERY] and not u2.violations,
          "probe: version only, then close")
    boot = os.path.join(os.path.dirname(path), "20261204-113317_boot-normal.pcapng")
    if os.path.exists(boot):
        upd = [raw for t, d, raw in capture.load(boot) if d == "out"]
        check(sent == upd, f"probe frames byte-identical to the Updater's first contact ({len(upd)} frames)"
              + ("" if sent == upd else f": ours {[r.hex() for r in sent]}, Updater {[r.hex() for r in upd]}"))
    check(not unit.violations or all("opening frame" not in x for x in unit.violations),
          "opening frame byte-identical to the Updater's")

    # step 4: the setup probe (first contact, then the second session up to the setup commands, close)
    u3 = sim.SimUnit([session.VERSION_REPLY] + replies[:4], Busy())
    got, closed = session.Session(u3, log=lambda *a: None).setup_probe()
    want3 = [session.VERSION_QUERY] + [m for m, _ in session.PRE] + session.SETUP
    check(u3.messages == want3 and got == replies[1:4] and closed and not u3.violations,
          "setup probe: version, pre-setup, aa000001/3/2 with the recorded answers, then a clean close")

    # the flash as the cli runs it: the Updater's first contact first, with progress reports
    u5 = sim.SimUnit([session.VERSION_REPLY] + replies, Busy())
    seen = []
    s5 = session.Session(u5, log=lambda *a: None)
    done5 = s5.flash(steps, first_contact=True, progress=lambda d, t, label: seen.append((d, label)))
    check(done5 and u5.messages == [session.VERSION_QUERY] + want and not u5.violations and s5.writing
          and seen[-1] == (len(steps), "done"),
          f"flash with first contact and progress: completes, {len(seen)} progress reports")
    k6 = 1 + [label for label, _, _, _ in steps].index("entry 3 part 1") + 1    # version + pre-setup reply first
    u6 = sim.SimUnit([session.VERSION_REPLY] + replies, Busy(), ("reply", k6, b"\1" * 8))
    s6 = session.Session(u6, log=lambda *a: None)
    try:
        s6.flash(steps, first_contact=True)
        e6 = None
    except session.Stop as e:
        e6 = e
    check(e6 is not None and s6.writing and s6.where == "entry 3 part 1" and u6.data_after_fault == 0,
          f"a stop during writing reports where ({s6.where!r}) and that writing had started")

    # the Pi (2026-12-06): another program's channels stay open on the unit and get keepalives all the time, and one
    # USB read can carry several frames. The flash must ignore the foreign frames and split packed reads.
    u7 = sim.SimUnit([session.VERSION_REPLY] + replies, Busy())
    noisy = Noisy(u7)
    s7 = session.Session(noisy, log=lambda *a: None)
    try:
        done7, e7 = s7.flash(steps, first_contact=True), None
    except session.Stop as e:
        done7, e7 = False, e
    check(done7 and e7 is None and u7.messages == [session.VERSION_QUERY] + want and not u7.violations
          and noisy.foreign_sent >= 0.9 * u7.t / 0.7 and noisy.packed > 300,
          f"flash with foreign keepalives ({noisy.foreign_sent}) and packed reads ({noisy.packed}): completes, "
          f"messages exact, no rule violations{'' if e7 is None else ': ' + str(e7)}")

    # step 5: the gather probe (as step 4, then the 16 entry queries, then close before 'entry 0 begin')
    u4 = sim.SimUnit([session.VERSION_REPLY] + replies[:20], Busy())
    waits, closed = session.Session(u4, log=lambda *a: None).gather_probe(steps)
    want4 = want3 + [m for label, m, _, _ in steps if label.startswith("query entry ")]
    check(u4.messages == want4 and len(waits) == 16 and closed and not u4.violations
          and not any(m[:4] == b"\xaa\0\0\x05" for m in u4.messages),
          f"gather probe: 16 entry queries answered, clean close, no entry begun "
          f"(simulated {u4.t:.0f} s, longest wait {max(w for _, w in waits):.0f} s)")

    # stop rules
    def run_fault(fault, label):
        u = sim.SimUnit(replies, Busy(), fault)
        try:
            session.Session(u, log=lambda *a: None).flash(steps)
            return u, None
        except session.Stop as e:
            return u, e

    pos = {label: k for k, (label, _, _, _) in enumerate(steps)}
    k = pos["query entry 3"] + 1
    u, e = run_fault(("reply", k, replies[k][:8] + bytes([9]) + replies[k][9:]), "")
    check(e is not None and not any(m[:4] == b"\xaa\0\0\x05" for m in u.messages),
          f"wrong entry query answer -> stops before anything is written ({e})")
    k = pos["entry 2 part 5"] + 1
    u, e = run_fault(("reply", k, bytes.fromhex("0100000000000000")), "")
    check(e is not None and u.data_after_fault == 0, f"non-zero part acknowledgement -> stops, no more data ({e})")
    k = len(session.PRE) + pos["entry 1 start"]
    u, e = run_fault(("silent", k), "")
    check(e is not None and u.data_after_fault == 0 and u.t - u.fault_time < session.UNIT_SILENT + 1.5,
          f"unit goes silent -> stops after ~{session.UNIT_SILENT:.0f} s, no more data ({e})")
    k = pos["setup aa000003"] + 1
    u, e = run_fault(("reply", k, replies[k] + b"\0\0\0\0"), "")
    check(e is not None and len(u.messages) == len(session.PRE) + pos["setup aa000003"] + 1,
          f"longer setup answer -> stops at once ({e})")
    return ok



class Noisy:
    """A link around SimUnit that behaves like the Pi's: keepalives on two foreign channels (ToneRelay's, left open)
    every ~0.7 s, alone or packed into the same read as the unit's own frames, and the unit's frames due at the
    same time packed into one read."""
    FOREIGN = [(0x03f0, 0x1002), (0x03ed, 0x1080)]

    def __init__(self, unit):
        self.unit, self.next_foreign, self.k = unit, 0.3, 0
        self.foreign_sent, self.packed = 0, 0

    def now(self):
        return self.unit.now()

    def send(self, raw):
        self.unit.send(raw)

    def _foreign(self):
        src, dst = self.FOREIGN[self.k % 2]
        self.k += 1
        self.foreign_sent += 1
        self.next_foreign += 0.7
        return frames.Frame(0x18, src, dst, self.k & 0xff, frames.CMD_IDLE, 0x0209, b"").encode()

    def recv(self, timeout):
        u = self.unit
        due = u.queue[0][0] if u.queue else None
        if self.next_foreign <= u.t + timeout and (due is None or self.next_foreign < due):
            if self.k % 3 == 0:                          # alone
                u.t = max(u.t, self.next_foreign)
                return self._foreign()
            if due is None:                              # packed, but nothing of the unit's to pack with
                u.t = max(u.t, self.next_foreign)
                return self._foreign()
        raw = u.recv(timeout)
        if raw is None:
            return None
        if self.next_foreign <= u.t:                     # a foreign frame packed in front
            raw = self._foreign() + raw
            self.packed += 1
        while u.queue and u.queue[0][0] <= u.t:          # the unit's own frames due now, in the same read
            more = u.recv(0.0)
            if more is None:
                break
            raw += more
            self.packed += 1
        return raw

def test_frames(path):
    fr = capture.load(path)
    bad = 0
    for t, d, raw in fr:
        try:
            ok = frames.decode(raw).encode() == raw
        except ValueError as e:
            ok = False
            print(f"  {t:10.3f} {d}: {e}")
        if not ok:
            bad += 1
            if bad <= 5:
                print(f"  {t:10.3f} {d}: round trip differs: {raw[:32].hex()}")
    print(f"{os.path.basename(path)}: {len(fr)} frames, {bad} failed")
    return bad == 0


def main(argv):
    if len(argv) < 2 or argv[0] not in ("frames", "plan", "session") or \
            (argv[0] != "frames" and len(argv) % 2 == 0):
        print(__doc__)
        return 2
    if argv[0] == "frames":
        ok = all([test_frames(p) for p in argv[1:]])
    else:
        test = test_plan if argv[0] == "plan" else test_session
        ok = all([test(c, h) for c, h in zip(argv[1::2], argv[2::2])])
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
