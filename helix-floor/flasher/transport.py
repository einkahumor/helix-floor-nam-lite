"""USB link to the Helix Floor's vendor interface (interface 0: bulk OUT 0x01 / IN 0x81), for session.py.

Only the Floor in normal or update mode (0e41:4248). It never resets the device, never changes its
configuration, and touches no other interface (audio, MIDI, HID stay with the operating system).
Every frame sent or received can be written to a log (time, direction, hex).

A background thread keeps one read posted on the IN endpoint all the time, as the Line 6 Updater does, and
queues what arrives; recv() takes from the queue. (Posting a read only after each write cost ~4.5 ms per 512-byte
window on macOS: step 6 run 2 took 53 min against the Updater's 41.) What goes over the wire is unchanged.
"""
import os
import queue
import sys
import threading
import time

import usb.backend.libusb1
import usb.core
import usb.util

VID, PID = 0x0e41, 0x4248
INTERFACE, EP_OUT, EP_IN = 0, 0x01, 0x81
WRITE_TIMEOUT_MS = 2000
READ_POLL_MS = 100              # the reader thread's read timeout: how fast it notices close()

LIBUSB_PATHS = ["/opt/homebrew/lib/libusb-1.0.dylib", "/usr/local/lib/libusb-1.0.dylib"]


class LinkError(Exception):
    pass


def _backend():
    for p in LIBUSB_PATHS:
        if os.path.exists(p):
            return usb.backend.libusb1.get_backend(find_library=lambda name, p=p: p)
    be = usb.backend.libusb1.get_backend()          # Linux: the system's libusb
    if be is None:
        raise LinkError("libusb not found (macOS: brew install libusb; Pi: apt install libusb-1.0-0)")
    return be


def interface_holder():
    """Linux: the driver bound to the Floor's interface 0 ('usbfs' = another libusb program has claimed it),
    or None. Interface 0 has no kernel driver of its own, so anything bound there is another program.
    Reads sysfs only. Elsewhere: None (the claim itself reports a busy interface)."""
    if not sys.platform.startswith("linux"):
        return None
    base = "/sys/bus/usb/devices"
    for d in os.listdir(base):
        try:
            with open(f"{base}/{d}/idVendor") as f, open(f"{base}/{d}/idProduct") as g:
                if (int(f.read(), 16), int(g.read(), 16)) != (VID, PID):
                    continue
        except (OSError, ValueError):
            continue
        for i in os.listdir(base):
            if i.startswith(d + ":") and i.endswith(f".{INTERFACE}"):
                drv = os.path.join(base, i, "driver")
                if os.path.exists(drv):
                    return os.path.basename(os.readlink(drv))
    return None


def present():
    """Is a Floor (0e41:4248) on USB? Only looks at the operating system's device list; opens nothing."""
    return usb.core.find(idVendor=VID, idProduct=PID, backend=_backend()) is not None


class UsbLink:
    def __init__(self, log_path=None, brief=False, dev=None):
        """brief: log only the first 48 bytes of frames longer than 64 bytes (a flash moves ~95 MB).
        dev: a stand-in device for tests (then nothing is claimed)."""
        self.log = open(log_path, "a") if log_path else None
        self.brief = brief
        self.t0 = time.monotonic()
        self.lock = threading.Lock()
        self.inbox = queue.Queue()
        self.stop_reader = threading.Event()
        self.detached = False
        if dev is not None:
            self.dev, self.fake = dev, True
            self._start_reader()
            return
        self.fake = False
        self.dev = usb.core.find(idVendor=VID, idProduct=PID, backend=_backend())
        if self.dev is None:
            raise LinkError("no Helix Floor (0e41:4248) on USB")
        self.detached = False
        holder = interface_holder()
        if holder:                     # never detach: whatever holds it (ToneRelay via usbfs, ...) keeps it
            raise LinkError(f"the unit's interface 0 is held by '{holder}' (another program, e.g. ToneRelay's "
                            f"hxbridge-usb service): stop it first; nothing was sent")
        try:
            usb.util.claim_interface(self.dev, INTERFACE)
        except usb.core.USBError as e:
            hint = (" (macOS: another program may hold the unit; quit HX Edit and the Line 6 Updater; if it "
                    "persists, check `log show --last 5m --predicate 'eventMessage CONTAINS \"HELIX\"'` for "
                    "'exclusive access')") if sys.platform == "darwin" else ""
            self._release()
            raise LinkError(f"can't claim the unit's interface 0: {e}{hint}")
        self._note("--", f"opened {VID:04x}:{PID:04x} interface {INTERFACE}")
        self._start_reader()

    def _start_reader(self):
        self.reader = threading.Thread(target=self._read_loop, name="helix-in", daemon=True)
        self.reader.start()

    def _read_loop(self):
        while not self.stop_reader.is_set():
            try:
                data = bytes(self.dev.read(EP_IN, 512, timeout=READ_POLL_MS))
            except usb.core.USBTimeoutError:
                continue
            except usb.core.USBError as e:
                if getattr(e, "errno", None) in (60, 110) or "timed out" in str(e).lower():
                    continue
                if not self.stop_reader.is_set():
                    self.inbox.put(LinkError(f"read failed: {e}"))
                return
            except Exception as e:                 # anything else: report it rather than die silently
                self.inbox.put(LinkError(f"read failed: {e!r}"))
                return
            self.inbox.put((self.now(), data))

    def now(self):
        return time.monotonic() - self.t0

    def send(self, raw):
        self._note(">>", raw[:48].hex() + f"... ({len(raw)} B)" if self.brief and len(raw) > 64 else raw.hex())
        try:
            n = self.dev.write(EP_OUT, raw, timeout=WRITE_TIMEOUT_MS)
        except usb.core.USBError as e:
            raise LinkError(f"write failed: {e}")
        if n != len(raw):
            raise LinkError(f"short write: {n} of {len(raw)} bytes")

    def recv(self, timeout):
        try:
            item = self.inbox.get(timeout=max(0.0, timeout))
        except queue.Empty:
            return None
        if isinstance(item, LinkError):
            raise item
        t, data = item
        self._note("<<", data[:48].hex() + f"... ({len(data)} B)" if self.brief and len(data) > 64 else data.hex(),
                   t)
        return data

    def close(self):
        self.stop_reader.set()
        if getattr(self, "reader", None) is not None:
            self.reader.join(timeout=2 * READ_POLL_MS / 1000 + 1)
        if self.fake:
            self.dev = None
        self._release()
        self._note("--", "closed")
        if self.log:
            self.log.flush()
            self.log.close()
            self.log = None

    def _release(self):
        if getattr(self, "dev", None) is None:
            return
        try:
            usb.util.release_interface(self.dev, INTERFACE)
        except usb.core.USBError:
            pass
        if self.detached:
            try:
                self.dev.attach_kernel_driver(INTERFACE)
            except usb.core.USBError:
                pass
        usb.util.dispose_resources(self.dev)
        self.dev = None

    def _note(self, d, text, t=None):
        if self.log:
            with self.lock:
                self.log.write(f"{self.now() if t is None else t:10.4f} {d} {text}\n")
