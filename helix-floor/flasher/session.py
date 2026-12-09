"""The flash session: frames on the unit's primary channel, request / reply, flow control, stop rules.
(docs/PI_FLASHER.md; the rules below come from the Updater recordings, docs/USB_CAPTURE.md.)

Talks to a Link (send raw frame, receive raw frame with a timeout, a clock). transport.py (not written yet) will
be the USB link; replay_test.py has a simulated unit. Nothing here touches USB.

Host rules, as the Updater does it:
- frames: magic 0x18 (0x28 on the opening frame), src = host channel, dst = 0x03ef, seq +1 per frame (the
  opening frame is seq 0, the next is 2), arg = 0x1000 + data bytes received from the unit (16 bits).
- data: a message is cut into frames of at most 496 bytes, in windows of 512 (496 + 16); the next window goes
  only when the unit's arg shows the whole previous window arrived.
- every data frame from the unit is acknowledged with a bare cmd 0x08 frame a few ms later (the Updater did so
  for ~99% of them; it merged the acknowledgement into a data frame, cmd 0x0c, only 45 times in 359,000 frames,
  so we never do).
- after ~1 s without sending, a cmd 0x10 keepalive.
- one reply per message (except where noted); the next message only after the reply.

Stop rules (docs/PI_FLASHER.md rule 3): any reply other than the expected one, a frame from another channel, the
channel closing, or no frame at all from the unit for UNIT_SILENT seconds -> Stop, nothing more is sent.
"""
import frames as fr

UNIT = 0x03ef
HOST = 0x1001
HOST_RX_START = 0x1000          # announced in our opening frame
UNIT_RX_START = 0x0200          # announced in the unit's answer
WINDOW = 512
ACK_DELAY = 0.002
KEEPALIVE = 1.0
UNIT_SILENT = 5.0               # the unit sends keepalives every second while busy
EPS = 1e-6                      # clock comparisons: a wake-up a hair early counts as on time
OPEN_ARG = 0x21000100           # as the Updater sends it: bytes 00 01 00 21 (meaning unknown). Probe run 1 and 2
                                # (2026-12-04) sent 21 00 01 00 by mistake; the unit didn't answer.
OPEN_FRAME_UPDATER = bytes.fromhex("0c0000280110ef03000000020001002100100000")   # recorded, every session
OPEN_BODY = bytes.fromhex("00100000")
OPEN_REPLY = bytes.fromhex("00020000")

# The opening exchanges before the plan (sent as recorded).
VERSION_QUERY = bytes.fromhex("010005000100000005")
VERSION_REPLY = bytes.fromhex("0000000018000000055032310000000000000000ffffffff200080035e1fd007")
VERSION_VARIABLE = {2: set(range(256))}      # byte 2 varies: 00 (Mac, clean), 05 (Mac; GK32K flash passed after it),
                                             # 02 (Pi, ToneRelay's channels still open on the unit). Likely other
                                             # sessions open on the unit; meaning not proven, so any value. Rest exact.
PRE = [(bytes.fromhex("000003000100000003"), None),                  # answered with an acknowledgement only
       (bytes.fromhex("01000000020000000000"), bytes.fromhex("00000300020000000000"))]


# The unit's reply to each command (aa0000NN -> body), identical in every recorded flash. aa000004's depends on
# the entry type (expected_replies).
REPLIES = {1: bytes.fromhex("01040404"),
           3: bytes.fromhex("100000000300000001000000000000000200000000000000030000000100000000000000"),
           2: bytes.fromhex("00000000"),
           5: bytes.fromhex("010000000010000004000000010000000100000010270000020000000100000010270000"
                            "030000000100000088130000040000000200000001000000"),
           6: bytes.fromhex("00000000"),
           7: bytes(8),
           9: bytes.fromhex("00000000"),
           0x0a: bytes(12)}
SETUP = [bytes([0xaa, 0, 0, n]) for n in (1, 3, 2)]     # as hxf_plan.SETUP


class Stop(Exception):
    """The session stopped; nothing more was sent after the cause."""


class Session:
    def __init__(self, link, log=print):
        self.link, self.log = link, log
        self.open_ = False
        self.pending = []               # frames from a USB read that carried several
        self.foreign = {}               # (src, dst) -> frames seen on other channels (ignored)

    # ---- frames -------------------------------------------------------------------------------------------
    def _send(self, cmd, body=b"", magic=0x18, seq=None, arg=None):
        if seq is None:
            seq = self.tx_seq
            self.tx_seq = (self.tx_seq + 1) & 0xff
        if cmd == fr.CMD_ACK:
            self.ack_due = None
        a = (self.rx_off & 0xffff) if arg is None else arg
        self.link.send(fr.Frame(magic, HOST, UNIT, seq, cmd, a, body).encode())
        self.last_tx = self.link.now()
        if cmd in (fr.CMD_DATA, fr.CMD_DATA_C):
            self.tx_off = (self.tx_off + len(body)) & 0xffff

    def _service(self):
        now = self.link.now() + EPS
        if self.ack_due is not None and now >= self.ack_due:
            self._send(fr.CMD_ACK)
        elif now - self.last_tx >= KEEPALIVE:
            self._send(fr.CMD_IDLE)

    def _recv(self, timeout):
        """The next frame on our channel (raw), or None after `timeout`. Splits reads that carry several frames.
        Frames on other channels are ignored (logged once per channel): another program's channels can stay open on
        the unit after it stops (ToneRelay's on the Pi, 2026-12-06), and the unit keeps sending keepalives on them."""
        end = self.link.now() + timeout
        while True:
            if not self.pending:
                raw = self.link.recv(max(0.0, end - self.link.now()))
                if raw is None:
                    return None
                self.pending = fr.split(raw)
            raw = self.pending.pop(0)
            f = fr.decode(raw)
            if (f.src, f.dst) == (UNIT, HOST):
                return raw
            key = (f.src, f.dst)
            if key not in self.foreign:
                self.log(f"ignoring frames on another channel {f.src:#06x} -> {f.dst:#06x} (cmd {f.cmd:#04x})")
            self.foreign[key] = self.foreign.get(key, 0) + 1

    def _step(self, until):
        """Handle one event (a frame from the unit, or a wake-up for an acknowledgement / keepalive / `until`).
        Returns the body if the frame carried data, else None."""
        now = self.link.now()
        wake = min(t for t in (until, self.last_tx + KEEPALIVE, self.ack_due) if t is not None)
        raw = self._recv(max(0.0, wake - now))
        if raw is None:
            if self.link.now() - self.last_rx > UNIT_SILENT:
                raise Stop(f"no frame from the unit for {UNIT_SILENT:.0f} s")
            self._service()
            return None
        self.last_rx = self.link.now()
        f = fr.decode(raw)
        if f.cmd == fr.CMD_OPEN:
            raise Stop("the unit closed the channel")
        self.unit_ack = f.arg & 0xffff
        if f.cmd in (fr.CMD_DATA, fr.CMD_DATA_C) and f.body:
            self.rx_off = (self.rx_off + len(f.body)) & 0xffff
            self.ack_due = self.link.now() + ACK_DELAY
            return f.body
        self._service()
        return None

    def _receive(self, until):
        """Handle frames until a data body arrives (returned) or `until` passes (None)."""
        while self.link.now() + EPS < until:
            body = self._step(until)
            if body is not None:
                return body
        return None

    def _wait_acked(self, timeout):
        """Wait until the unit's arg shows everything we sent; returns a data body if one arrived first."""
        end = self.link.now() + timeout
        while self.unit_ack != self.tx_off:
            if self.link.now() >= end:
                raise Stop(f"the unit didn't take the data within {timeout:.0f} s")
            body = self._step(end)
            if body is not None:
                return body
        return None

    # ---- messages -----------------------------------------------------------------------------------------
    def send_message(self, msg, timeout=10.0):
        """Send one message in 512-byte windows; returns a reply body if the unit answered before the last ack."""
        early = None
        for w in range(0, len(msg), WINDOW):
            if w:
                early = self._wait_acked(timeout) or early
                if early is not None:
                    raise Stop(f"the unit answered in the middle of a message: {early[:16].hex()}")
            win = msg[w:w + WINDOW]
            for k in range(0, len(win), fr.MAX_BODY):
                self._send(fr.CMD_DATA, win[k:k + fr.MAX_BODY])
        return None

    def request(self, msg, expect, label, timeout=10.0, variable=None):
        """Send msg and require exactly one reply equal to expect (bytes in `variable` may take the listed
        values). expect None: no reply, only the acknowledgement."""
        self.send_message(msg, timeout)
        if expect is None:
            body = self._wait_acked(timeout)
            if body is not None:
                raise Stop(f"{label}: unexpected reply {body.hex()}")
            return None
        body = self._receive(self.link.now() + timeout)
        if body is None:
            raise Stop(f"{label}: no reply within {timeout:.0f} s")
        if not _matches(body, expect, variable or {}):
            raise Stop(f"{label}: unexpected reply {body.hex()} (expected {expect.hex()})")
        return body

    # ---- channel ------------------------------------------------------------------------------------------
    def drain(self, quiet=0.1, limit=2.0):
        """Read and discard anything the unit still holds from an earlier session (the Updater keeps reads posted
        before it opens). Returns the frames discarded."""
        got, end = [], self.link.now() + limit
        while self.link.now() < end:
            raw = self.link.recv(quiet)
            if raw is None:
                break
            got.extend(fr.split(raw))
        self.pending = []
        if got:
            self.log(f"discarded {len(got)} frame(s) left from an earlier session: {[r[:16].hex() for r in got]}")
        return got

    def open(self):
        self.drain()
        self.tx_seq, self.rx_off, self.tx_off = 0, HOST_RX_START, UNIT_RX_START
        self.unit_ack, self.ack_due = UNIT_RX_START, None
        self.last_rx = self.link.now()
        self._send(fr.CMD_OPEN, OPEN_BODY, magic=0x28, arg=OPEN_ARG)
        self.tx_seq = 2
        raw = self._recv(5.0)
        if raw is None:
            raise Stop("no answer to the opening frame")
        f = fr.decode(raw)
        if (f.src, f.dst, f.cmd, f.magic, f.body) != (UNIT, HOST, fr.CMD_OPEN, 0x28, OPEN_REPLY):
            raise Stop(f"unexpected answer to the opening frame: {raw[:20].hex()}")
        self.last_rx = self.link.now()
        self.open_ = True

    def close(self):
        if self.open_:
            if self.ack_due is not None:        # the Updater acknowledges the last reply before closing
                self._send(fr.CMD_ACK)
            self._send(fr.CMD_OPEN)
            self.open_ = False
            # the unit answers the close with a bare cmd 0x02 frame; read it (keepalives / acks may come first)
            end = self.link.now() + 2.0
            while self.link.now() < end:
                raw = self._recv(end - self.link.now())
                if raw is None:
                    self.log("the unit didn't answer the close within 2 s")
                    return False
                f = fr.decode(raw)
                if f.cmd == fr.CMD_OPEN and (f.src, f.dst) == (UNIT, HOST):
                    return True
            return False

    # ---- the Updater's sequence ---------------------------------------------------------------------------
    def probe(self):
        """Open, version query, close: what the Updater does first. Writes nothing."""
        self.open()
        v = self.request(VERSION_QUERY, VERSION_REPLY, "version", variable=VERSION_VARIABLE)
        self.close()
        return v

    def setup_probe(self):
        """Test step 4: the Updater's first contact (probe), then its second session up to and including the three
        setup commands (aa000001, aa000003, aa000002), then close. Nothing is written; the meaning of the setup
        commands is not known (docs/PI_FLASHER.md)."""
        self.probe()
        self.open()
        for msg, expect in PRE:
            self.request(msg, expect, "pre-setup")
        got = [self.request(m, REPLIES[m[3]], f"setup aa0000{m[3]:02x}") for m in SETUP]
        closed = self.close()
        return got, closed

    def gather_probe(self, steps):
        """Test step 5: as setup_probe, then the 16 entry queries ('Gathering Information'), then close before the
        first entry begins. Nothing is written. steps: expected_replies(...) for a .hxf (for the entry types).
        Returns [(entry, seconds)] and whether the close was answered."""
        queries = [s for s in steps if s[0].startswith("query entry ")]
        if len(queries) != 16:
            raise Stop(f"{len(queries)} entry queries in the plan, expected 16")
        self.probe()
        self.open()
        for msg, expect in PRE:
            self.request(msg, expect, "pre-setup")
        for m in SETUP:
            self.request(m, REPLIES[m[3]], f"setup aa0000{m[3]:02x}")
        waits = []
        for label, msg, expect, timeout in queries:
            t = self.link.now()
            self.request(msg, expect, label, timeout=timeout)
            waits.append((int(label.split()[-1]), self.link.now() - t))
            self.log(f"{label}: answered as recorded after {waits[-1][1]:.1f} s")
        closed = self.close()
        return waits, closed

    def flash(self, steps, confirm=lambda: True, stop_before_writing=False, first_contact=False,
              progress=lambda done, total, label: None):
        """steps: hxf_plan.plan() with expected replies (replay_test / cli build them via expected_replies).
        first_contact: the Updater's version probe first (as it does). The unit is only written after
        'entry 0 begin'; stop_before_writing ends the session before it. self.where = the last step started,
        self.writing = whether 'entry 0 begin' was sent (for reporting a stop)."""
        self.where, self.writing = "connect", False
        if first_contact:
            self.probe()
        self.open()
        for msg, expect in PRE:
            self.where = "pre-setup"
            self.request(msg, expect, "pre-setup")
        for k, (label, msg, expect, timeout) in enumerate(steps):
            if label == "entry 0 begin":
                if stop_before_writing:
                    self.log("stopping before the first entry (nothing written)")
                    self.close()
                    return False
                if not confirm():
                    self.close()
                    return False
                self.writing = True
            self.where = label
            progress(k, len(steps), label)
            self.request(msg, expect, label, timeout=timeout)
        progress(len(steps), len(steps), "done")
        return True                     # the unit restarts after the restart command; the channel is gone


def expected_replies(plan, entries, l6ia_types=None):
    """-> list of (label, msg, expected reply, timeout) for Session.flash, from hxf_plan.plan()."""
    types = {e["index"]: e["type"] for e in entries}
    fixed = REPLIES
    out = []
    for label, msg in plan:
        n = msg[3]
        # Timeouts: the unit works for a long time on the entry queries (up to ~130 s recorded), the entry begin
        # (entry 15: ~61 s, probably erasing) and the entry end (~27 s); it sends a keepalive every second
        # meanwhile, so a dead unit is still caught after UNIT_SILENT. Step 6 run 1 stopped at entry 15's begin
        # with the old 30 s timeout.
        if n == 4:
            i = int.from_bytes(msg[4:8], "little")
            exp = bytes.fromhex("0100000000008003") + bytes([types[i], 0, 0, 0]) + bytes.fromhex("04000000") + bytes(12)
            timeout = 900.0
        else:
            exp = fixed[n]
            timeout = 900.0 if n in (5, 9) else 30.0
        out.append((label, msg, exp, timeout))
    return out


def _matches(body, expect, variable):
    if len(body) != len(expect):
        return False
    return all(b == e or (i in variable and b in variable[i]) for i, (b, e) in enumerate(zip(body, expect)))
