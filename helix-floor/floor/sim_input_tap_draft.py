#!/usr/bin/env python3
"""InputTap draft (docs/IO_ROUTING_RESEARCH.md): one primitive that gives a block any input, on either DSP.

Offline research only: assembles InputTap into the dead code of unused primitive 0x238f and runs it in ssim
against the stock code of the stock image. Builds nothing.

State (4 DM words): word 0 = the link channel of the input (the same as the stock link receive 0x232b, so its
control 0x611246 / pid 1 sets it); words 1..3 = the stock reader's own state on DSP0.
  DSP1 (DM(0xc7360) != 0): the stock link receive (0x8da35), which copies DSP0's frame channel.
  DSP0 (DM(0xc7360) == 0): the stock hardware reader of that input, with zero latency.
Registry row (planned): [id, 0x60fd4d (stock 4-word DM clear, row 0x236), 0, 0, 0x611246, ITAP, 4, 0].

usage: sim_input_tap_draft.py [stock.l6ia]
"""
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "sharc"))
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
import sasm  # noqa: E402
import ssim  # noqa: E402
from stage_bus_peek import view  # noqa: E402

DSPID = 0xc7360                     # 0 on DSP0, 1 on DSP1: set at boot by 0x609daf from pin register 0x1c31 bit 13
RECV = 0x8da35                      # stock link receive (0x232b)
RET, GTR, AUX, MIC, SPDIF, VDI, USB = 0x8ce60, 0x8ce55, 0x8ce6e, 0x8ce71, 0x8ce8a, 0x8ce8c, 0x8ce74
LO, HI = 0x8d48f, 0x8d4bc           # 0x238f's code: 45 instructions, no branch from elsewhere into it
SRC = f"""
.section pm {LO:#x}
ITAP:   R0 = DM({DSPID:#x});
        R0 = PASS R0;
        IF NE JUMP {RECV:#x};       // DSP1: the stock link receive, state word 0 = channel
        R0 = DM(0, I0);             // DSP0: link channel -> the stock reader of that input
        MODIFY(I0, 1);              // the reader's state = our words 1..3 (the dispatcher reloads I0 per member)
        R1 = 36;
        R2 = R0 - R1;
        IF GE JUMP t_usb;           // 36..43 USB in 1..8
        R1 = 34;
        R2 = R0 - R1;
        DM(0, I0) = R2;
        IF GE JUMP {SPDIF:#x};      // 34, 35 S/PDIF L, R
        R1 = 33;
        COMP(R0, R1);
        IF EQ JUMP {AUX:#x};        // 33 Aux
        R1 = 32;
        COMP(R0, R1);
        IF EQ JUMP {MIC:#x};        // 32 Mic (raw)
        R1 = 30;
        R2 = R0 - R1;
        DM(0, I0) = R2;
        IF GE JUMP {VDI:#x};        // 30, 31 Variax
        R1 = 29;
        COMP(R0, R1);
        R2 = 2;
        DM(0, I0) = R2;
        IF EQ JUMP {GTR:#x};        // 29 Guitar (the reader's channel 2: both ADC halves combined)
        R1 = 28;
        COMP(R0, R1);
        IF EQ JUMP {MIC:#x};        // 28 Mic
        R1 = 24;
        R2 = R0 - R1;
        DM(0, I0) = R2;
        IF GE JUMP {RET:#x};        // 24..27 Return 1..4
zero:   R0 = 0;                     // anything else: silence
        L2 = 0;
        LCNTR = 16, DO z1 UNTIL LCE;
z1:     DM(I2, 1) = R0;
        RTS (LR);
t_usb:  R1 = 7;
        COMP(R2, R1);
        DM(0, I0) = R2;
        IF LE JUMP {USB:#x};
        JUMP zero;
"""
# link channel -> (stock reader, its channel), as DSP0's system graph 0x600000 feeds its link sends
MAP = {**{24 + k: (RET, k) for k in range(4)}, 28: (MIC, 0), 29: (GTR, 2), 30: (VDI, 0), 31: (VDI, 1),
       32: (MIC, 0), 33: (AUX, 0), 34: (SPDIF, 0), 35: (SPDIF, 1), **{36 + k: (USB, k) for k in range(8)}}
CODEC, USBB, SPD, VAR, FRAME = 0x20000, 0x20200, 0x20400, 0x20500, 0x20800
ST_T, OUT_T, ST_R, OUT_R = 0x10000, 0x10200, 0x11000, 0x11200
SKIP = {0x00, 0x01, 0x02, 0x10}     # R0..R2, I0: InputTap's own scratch


def _frac_ops():
    """The Guitar reader's fractional multiplies (SSF), which ssim doesn't model: added here only, for this test.
    Opcodes 01yxf10r (MRF = Rx * Ry), 01yxf00r (Rn = Rx * Ry), 11yxf00r (Rn = MRF - Rx * Ry); y = x = f = 1, r = 0."""
    orig = ssim.Sim._compute1
    M32 = 0xffffffff

    def acc80(s):
        return (ssim.sx(s.mrf[2] & 0xffff, 16) << 64) | (s.mrf[1] << 32) | s.mrf[0]

    def comp(self, c):
        if c and not c >> 22 and (c >> 20 & 3) == 1 and (c >> 12 & 0xff) in (0x7c, 0x78, 0xf8):
            op, n, x, y = c >> 12 & 0xff, c >> 8 & 15, c >> 4 & 15, c & 15
            p = (ssim.s32(self.u[x]) * ssim.s32(self.u[y])) << 1
            if op == 0x7c:
                self.mrf[0], self.mrf[1], self.mrf[2] = p & M32, (p >> 32) & M32, (p >> 64) & 0xffff
            else:
                v = p if op == 0x78 else acc80(self) - p
                self.u[n] = (v >> 32) & M32
            return
        return orig(self, c)
    ssim.Sim._compute1 = comp


_frac_ops()


def load(path):
    data, _ = pa.load_l6ia_from_any(path)
    e = l6ia.parse(data)[2]
    e2 = data[e['payload_off']: e['payload_off'] + e['payload_len']]
    return view(list(struct.unpack('<%dI' % (len(e2) // 4), e2)))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "../build/floor2_stock.l6ia")
    pm, dm = load(path)
    secs, syms = sasm.assemble(SRC, "input_tap.asm")
    code = {s.addr + k: w for s in secs for k, w in enumerate(s.words)}
    n_code = len(code)
    assert min(code) == LO and max(code) < HI, f"InputTap {n_code} instructions, room {HI - LO}"
    assert syms["ITAP"] == LO
    pm2 = dict(pm)
    pm2.update(code)
    rnd = random.Random(14)
    f2b = ssim.f2b
    ok = [True]
    n_max = [0]

    def check(cond, msg):
        if not cond:
            ok[0] = False
            print("FAIL", msg)

    def fill(mem, loud=False):
        amp = 0x7fffffff if loud else 0x00ffffff
        for k in range(128):
            mem[CODEC + k] = rnd.randint(-amp, amp) & 0xffffffff
            mem[USBB + k] = rnd.randint(-amp, amp) & 0xfffffffe          # LSB = frame marker: none
        mem[USBB + 3] |= 1                                              # one marker: the reader realigns
        for k in range(32):
            mem[SPD + k] = rnd.randint(-amp, amp) & 0xffffffff
            mem[VAR + k] = rnd.randint(-amp, amp) & 0xffffffff
        for k in range(64 * 16):
            mem[FRAME + k] = f2b(rnd.uniform(-1, 1))

    def run(entry, mem, state, out):
        s = ssim.Sim()
        s.pm.update(pm2)
        s.dm.update(mem)
        for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)):
            s.set(0x20 + k, v)
        s.set(0x16, 0x9000)
        s.set(0x17, 0x9000)
        s.set(0x40, state)
        s.set(0x41, 0x10f00)
        s.set(0x42, out)
        ws, wr0 = [], s.wr
        s.wr = lambda a, v: (ws.append(a & 0xffffffff), wr0(a, v))[1]
        n = s.call(entry, limit=20000)
        n_max[0] = max(n_max[0], n)
        return s, set(ws), n

    base = dict(dm)
    base.update({0xc74db: CODEC, 0xc74dc: USBB, 0xc7e9e: SPD, 0xc7ea0: VAR, 0xc74d3: FRAME})
    chans = list(range(-2, 70)) + [0x7fffffff]
    for dsp in (0, 1):
        mem = dict(base)
        mem[DSPID] = dsp
        for ch in chans:
            env_t = [0, 0]                          # the guitar reader's envelope: InputTap words 2, 3
            env_r = [0, 0]
            for cyc in range(4):
                fill(mem, loud=cyc in (1, 2))
                m_t = dict(mem)
                m_t.update({ST_T: ch & 0xffffffff, ST_T + 1: 0x5a5a5a5a, ST_T + 2: env_t[0], ST_T + 3: env_t[1]})
                m_t.update({OUT_T + k: f2b(-9.0) for k in range(16)})
                s_t, ws_t, n = run(syms["ITAP"], m_t, ST_T, OUT_T)
                got = [s_t.dm.get(OUT_T + k) for k in range(16)]
                env_t = [s_t.dm[ST_T + 2], s_t.dm[ST_T + 3]]
                m_r = dict(mem)
                m_r.update({OUT_R + k: f2b(-9.0) for k in range(16)})
                if dsp == 1:
                    entry, rst = RECV, [ch & 0xffffffff]
                elif ch in MAP:
                    entry, rch = MAP[ch]
                    rst = [rch] + env_r
                else:
                    entry, rst = None, None
                tag = f"DSP{dsp} ch {ch} cycle {cyc}"
                if entry is None:
                    check(got == [0] * 16, f"{tag}: not silent")
                    check(ws_t <= set(range(OUT_T, OUT_T + 16)) | {ST_T + 1}, f"{tag}: writes {sorted(map(hex, ws_t))}")
                    continue
                m_r.update({ST_R + k: v for k, v in enumerate(rst)})
                s_r, ws_r, _ = run(entry, m_r, ST_R, OUT_R)
                want = [s_r.dm.get(OUT_R + k) for k in range(16)]
                check(got == want, f"{tag}: output differs from the stock reader")
                if dsp == 0 and ch in MAP:
                    env_r = [s_r.dm[ST_R + 1], s_r.dm[ST_R + 2]]
                    check(env_t == env_r, f"{tag}: reader state differs")
                    check(s_t.dm[ST_T] == ch, f"{tag}: the channel word changed")
                # registers: as the stock reader leaves them, except InputTap's scratch R0..R2, I0
                diff = [hex(c) for c in range(128) if c not in SKIP and s_t.u[c] != s_r.u[c]
                        and not (0x10 <= c < 0x18 and s_t.u[c] - OUT_T == s_r.u[c] - OUT_R)
                        and not (0x40 <= c < 0x48 and (c - 0x40) in (0, 2))]
                check(not diff, f"{tag}: registers differ from the stock reader: {diff}")
                rel_t = {a - OUT_T if OUT_T <= a < OUT_T + 16 else (a - ST_T + 0x1000 if ST_T <= a < ST_T + 4 else a)
                         for a in ws_t}
                rel_r = {a - OUT_R if OUT_R <= a < OUT_R + 16 else (a - ST_R + 0x1000 if ST_R <= a < ST_R + 4 else a)
                         for a in ws_r}
                if dsp == 0:
                    rel_r = {a + 1 if 0x1000 <= a < 0x1004 else a for a in rel_r} | {0x1001}
                check(rel_t == rel_r, f"{tag}: writes {sorted(map(hex, rel_t))} vs stock {sorted(map(hex, rel_r))}")
    print(f"InputTap: {n_code} instructions at {LO:#x}..{LO + n_code:#x} (room {HI - LO}); "
          f"at most {n_max[0]} instructions a call")
    print("ALL PASS" if ok[0] else "SOME FAILED")
    return 0 if ok[0] else 1


if __name__ == "__main__":
    sys.exit(main())
