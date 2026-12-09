"""A simulated unit for testing session.py offline (docs/PI_FLASHER.md step 2). Virtual clock, no USB.

It answers like the recorded unit: the opening answer, an acknowledgement per 512 bytes received, and for each
complete message the next recorded reply (after a 'busy' wait for the entry queries and entry ends, with
keepalives every second meanwhile). It also checks the host against the Updater's rules and can inject faults.
"""
import heapq

import frames as fr
import session as ss

NO_REPLY = {bytes.fromhex("000003000100000003")}       # answered with an acknowledgement only


class SimUnit:
    def __init__(self, replies, busy=None, fault=None):
        """replies: the recorded reply bodies, in order. busy(msg) -> seconds before replying.
        fault: None, ('reply', k, body): the k-th reply replaced; ('silent', k): silent after the k-th message."""
        self.replies, self.busy, self.fault = list(replies), busy or (lambda m: 0.001), fault
        self.t = 0.0
        self.queue = []                     # (time, n, raw) frames to the host
        self.n = 0
        self.seq = 0
        self.rx = ss.UNIT_RX_START          # data bytes received from the host (+ start)
        self.since_ack = 0
        self.msg = None
        self.want = 0
        self.messages = []                  # complete host messages, in order
        self.part_splits = []               # frame sizes of each part message
        self.reply_k = 0
        self.silent = False
        self.busy_until = None
        self.violations = []
        self.delivered = 0                  # data bytes delivered to the host
        self.host_seq = None
        self.host_sent = ss.UNIT_RX_START
        self.last_host_t = None
        self.await_ack_since = None
        self.fault_time = None
        self.frames_after_fault = 0
        self.data_after_fault = 0
        self.host_cmds = {}                 # host frames by cmd
        self.data_frames_to_host = 0        # data frames delivered to the host

    # ---- link side ----------------------------------------------------------------------------------------
    def now(self):
        return self.t

    def recv(self, timeout):
        end = self.t + timeout
        if self.queue and self.queue[0][0] <= end:
            t, _, raw = heapq.heappop(self.queue)
            self.t = max(self.t, t)
            f = fr.decode(raw)
            if f.cmd != fr.CMD_OPEN:
                self.last_delivered_arg = f.arg & 0xffff
            if f.cmd in (fr.CMD_DATA, fr.CMD_DATA_C) and f.body:
                self.delivered += len(f.body)
                self.data_frames_to_host += 1
                self.await_ack_since = self.t
            return raw
        self.t = end
        return None

    def send(self, raw):
        f = fr.decode(raw)
        self._check_host(f)
        if self.fault_time is not None:
            self.frames_after_fault += 1
            if f.cmd in (fr.CMD_DATA, fr.CMD_DATA_C):
                self.data_after_fault += 1
        if self.silent:
            return
        if f.cmd == fr.CMD_OPEN:
            if f.magic == 0x28:
                self.seq, self.rx, self.since_ack, self.delivered = 0, ss.UNIT_RX_START, 0, 0
                self.host_sent = self.last_delivered_arg = ss.UNIT_RX_START
                self._out(fr.CMD_OPEN, ss.OPEN_REPLY, magic=0x28, arg=0x01000100, delay=0.0005)
                self.seq = 2
            else:
                self._out(fr.CMD_OPEN, delay=0.0005)          # the unit answers a close
            return
        if f.cmd not in (fr.CMD_DATA, fr.CMD_DATA_C) or not f.body:
            return
        self.rx = (self.rx + len(f.body)) & 0xffff
        self.since_ack += len(f.body)
        done = self._assemble(f.body)
        if done is not None:
            self._on_message(done)
        elif self.since_ack >= ss.WINDOW:
            self.since_ack = 0
            self._out(fr.CMD_ACK, delay=0.0008)

    # ---- unit behaviour -----------------------------------------------------------------------------------
    def _out(self, cmd, body=b"", magic=0x18, arg=None, delay=0.0005):
        a = self.rx if arg is None else arg
        raw = fr.Frame(magic, ss.UNIT, ss.HOST, self.seq, cmd, a, body).encode()
        self.seq = (self.seq + 1) & 0xff
        self.n += 1
        heapq.heappush(self.queue, (self.t + delay, self.n, raw))

    def _assemble(self, body):
        if self.msg is None:
            if body[:4] == b"\xaa\0\0\x07" and len(body) >= 20:
                self.msg, self.want, self.split = bytearray(), 20 + 4 * int.from_bytes(body[16:20], "little"), []
            else:
                return body
        self.msg += body
        self.split.append(len(body))
        if len(self.msg) >= self.want:
            m, self.msg = bytes(self.msg), None
            self.part_splits.append(self.split)
            return m
        return None

    def _on_message(self, m):
        self.messages.append(m)
        self.since_ack = 0
        k = len(self.messages) - 1
        if self.fault and self.fault[0] == "silent" and k == self.fault[1]:
            self.silent, self.fault_time = True, self.t
            return
        if m in NO_REPLY:
            self._out(fr.CMD_ACK, delay=0.17)
            return
        if self.reply_k >= len(self.replies):
            self.violations.append(f"message {k} ({m[:8].hex()}) beyond the recorded replies")
            return
        body = self.replies[self.reply_k]
        if self.fault and self.fault[0] == "reply" and self.reply_k == self.fault[1]:
            body, self.fault_time = self.fault[2], self.t
        self.reply_k += 1
        wait = self.busy(m)
        if wait > 0.05:
            self._out(fr.CMD_ACK, delay=0.1)
            for s in range(1, int(wait)):
                self._out(fr.CMD_IDLE, delay=float(s))
        self._out(fr.CMD_DATA, body, delay=wait)

    # ---- the host's rules ---------------------------------------------------------------------------------
    def _check_host(self, f):
        v = self.violations
        self.host_cmds[f.cmd] = self.host_cmds.get(f.cmd, 0) + 1
        if (f.src, f.dst) != (ss.HOST, ss.UNIT):
            v.append(f"host frame on channel {f.src:#x}->{f.dst:#x}")
        if f.cmd == fr.CMD_OPEN and f.magic == 0x28:
            self.host_seq, self.just_opened = 0, True
            if f.encode() != ss.OPEN_FRAME_UPDATER:
                v.append(f"opening frame {f.encode().hex()} differs from the Updater's {ss.OPEN_FRAME_UPDATER.hex()}")
        else:
            exp = 2 if self.just_opened else (self.host_seq + 1) & 0xff
            self.just_opened = False
            if f.seq != exp:
                v.append(f"t={self.t:.3f}: host seq {f.seq}, expected {exp}")
            self.host_seq = f.seq
            if (f.arg & 0xffff) != ((ss.HOST_RX_START + self.delivered) & 0xffff):
                v.append(f"t={self.t:.3f}: host arg {f.arg & 0xffff:#x}, expected "
                         f"{(ss.HOST_RX_START + self.delivered) & 0xffff:#x}")
            if f.cmd in (fr.CMD_DATA, fr.CMD_DATA_C):
                outstanding = (self.host_sent + len(f.body) - self.acked_by_unit()) & 0xffff
                if outstanding > ss.WINDOW:
                    v.append(f"t={self.t:.3f}: {outstanding} bytes unacknowledged (window {ss.WINDOW})")
                self.host_sent = (self.host_sent + len(f.body)) & 0xffff
        if self.await_ack_since is not None:
            if self.t - self.await_ack_since > 0.05:
                v.append(f"t={self.t:.3f}: unit data not acknowledged for {self.t - self.await_ack_since:.3f} s")
            self.await_ack_since = None
        if self.last_host_t is not None and self.t - self.last_host_t > 1.2:
            v.append(f"t={self.t:.3f}: host silent for {self.t - self.last_host_t:.2f} s")
        self.last_host_t = self.t

    def acked_by_unit(self):
        """The arg of the last frame the host has received from us (what the host may count as acknowledged)."""
        return self.last_delivered_arg if hasattr(self, "last_delivered_arg") else ss.UNIT_RX_START
