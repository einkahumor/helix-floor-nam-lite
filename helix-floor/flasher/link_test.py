"""Offline test of transport.UsbLink's reader thread: a stand-in USB device drives the simulated unit (sim.py) in
real time, so the real link code (thread, queue, timeouts, close) runs without hardware.

usage (from helix-floor/):  ../.venv/bin/python flasher/link_test.py <capture.pcapng> <file.hxf>
                            ../.venv/bin/python flasher/link_test.py          (no recording: probe + lost device only;
                                                                              for the Pi, which holds no recordings)
"""
import os
import sys
import threading
import time

import usb.core

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capture  # noqa: E402
import hxf_plan  # noqa: E402
import replay_test  # noqa: E402
import session  # noqa: E402
import sim  # noqa: E402
import transport  # noqa: E402


class FakeDev:
    """Looks like a pyusb device to UsbLink: write() feeds the simulated unit, read() returns its frames once
    their (real) time has come, or raises USBTimeoutError."""

    def __init__(self, unit):
        self.unit, self.t0, self.lock = unit, time.monotonic(), threading.Lock()

    def _now(self):
        return time.monotonic() - self.t0

    def write(self, ep, data, timeout):
        with self.lock:
            self.unit.t = max(self.unit.t, self._now())
            self.unit.send(bytes(data))
        return len(data)

    def read(self, ep, n, timeout):
        end = time.monotonic() + timeout / 1000
        while True:
            with self.lock:
                q = self.unit.queue
                if q and q[0][0] <= self._now():
                    self.unit.t = max(self.unit.t, self._now())
                    raw = self.unit.recv(0.0)
                    if raw is not None:
                        return raw
            if time.monotonic() >= end:
                raise usb.core.USBTimeoutError("timed out")
            time.sleep(0.0002)


def main(argv):
    ok = True

    def check(cond, what):
        nonlocal ok
        print(f"  {'ok ' if cond else 'BAD'} {what}")
        ok = ok and cond

    # probe through the threaded link, with a left-over frame waiting
    unit = sim.SimUnit([session.VERSION_REPLY])
    unit._out(0x02, delay=0.0)
    link = transport.UsbLink(dev=FakeDev(unit))
    msgs = []
    v = session.Session(link, log=msgs.append).probe()
    link.close()
    check(v == session.VERSION_REPLY and not unit.violations and any("discarded 1" in m for m in msgs)
          and not link.reader.is_alive(), "probe through the reader thread; left-over frame discarded; thread stopped")

    # the first entries of a flash (entries 0..3), timed: the unit answers windows at once here
    if argv:
        ok = flash_part(argv, check) and ok
    return finish(check, ok)


def flash_part(argv, check):
    path, hxf_path = argv
    data, entries = hxf_plan.load(hxf_path)
    steps = session.expected_replies(hxf_plan.plan(data, entries), entries)
    replies = replay_test.recorded_replies(capture.load(path))
    upto = [label for label, _, _, _ in steps].index("entry 3 end") + 1
    unit = sim.SimUnit([session.VERSION_REPLY] + replies, lambda m: 0.001)
    link = transport.UsbLink(dev=FakeDev(unit))
    s = session.Session(link, log=lambda *a: None)
    t = time.monotonic()
    s.flash(steps[:upto], first_contact=True)
    dt = time.monotonic() - t
    link.close()
    parts = sum(1 for label, _, _, _ in steps[:upto] if " part " in label)
    want = [session.VERSION_QUERY] + [m for m, _ in session.PRE] + [m for _, m, _, _ in steps[:upto]]
    check(unit.messages == want and not unit.violations,
          f"entries 0..3 ({parts} parts) through the reader thread: messages exact, no rule violations")
    print(f"      {dt:.1f} s, {1000 * dt / parts:.1f} ms per part of host-side overhead (the unit itself adds ~10 ms "
          f"per 512-byte window, ~0.32 s per part)")
    return unit.messages == want and not unit.violations


def finish(check, ok):
    # a read error in the thread reaches the session as a LinkError
    class Broken(FakeDev):
        def read(self, ep, n, timeout):
            raise usb.core.USBError("No such device (it may have been disconnected)")
    link = transport.UsbLink(dev=Broken(sim.SimUnit([])))
    try:
        link.recv(1.0)
        err = None
    except transport.LinkError as e:
        err = e
    link.close()
    check(err is not None, f"a lost device is reported ({err})")
    ok = ok and err is not None
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
