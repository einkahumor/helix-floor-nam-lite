#!/usr/bin/env python3
"""InputTap v2 draft (docs/GATE_KEY_PORT_PLAN.md, step 0): the Key index in, any input out, on either DSP.

Offline research only: assembles InputTap v2 into the dead code of unused primitives 0x100 (entry) and 0x209
(tail) and runs it in ssim against the stock code of the stock image. Builds nothing.

State (4 DM words, cleared by the stock 4-word init 0x60fd4d): word 0 = the Key index (control 0x611246, pid 1);
word 1 = scratch (DSP1: the link channel; DSP0: the reader's channel); words 2, 3 = the Guitar reader's state.
  index 0 (Self): returns at once and writes nothing (the gate keeps its own signal in the key buffer)
  index 1..19: DSP1 -> the stock link receive of that input's channel; DSP0 -> the stock reader of that input
  anything else: silence
Key list (owner, 2026-12-14): Self, Guitar, Aux, Mic, Return 1..4, S/PDIF L, S/PDIF R, USB 1..8, Variax,
Variax Mags. Mic is link 28 on DSP1 (the Mic as path 2 gets it) and the raw Mic reader on DSP0.

usage: sim_input_tap_v2_draft.py [stock.l6ia]
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim_input_tap_draft as v1  # noqa: E402  (its import adds the fractional multiplies to ssim)
from sim_input_tap_draft import ssim, sasm, load  # noqa: E402

DSPID, RECV = v1.DSPID, v1.RECV
RET, GTR, AUX, MIC, SPDIF, VDI, USB = v1.RET, v1.GTR, v1.AUX, v1.MIC, v1.SPDIF, v1.VDI, v1.USB
A_LO, A_HI = 0x8d0a5, 0x8d0cb      # 0x100's code: 38 instructions, nothing branches in
B_LO, B_HI = 0x8d3c1, 0x8d3d6      # 0x209's code: 21 instructions, only its own branches inside
# (index range start, its first link channel, the DSP0 reader); the reader's channel = index - start
RANGES = [(18, 30, VDI), (10, 36, USB), (8, 34, SPDIF), (4, 24, RET), (3, 28, MIC), (2, 33, AUX)]
N_IDX = 20
chain = "\n".join(f"""        R1 = {lo};
        R3 = {ch};
        R5 = {rd:#x};
        R2 = R0 - R1;
        IF GE JUMP go;""" for lo, ch, rd in RANGES)
SRC = f"""
.section pm {A_LO:#x}
ITAP:   R0 = DM(0, I0);             // the Key index
        R0 = PASS R0;
        IF LE RTS (LR);             // Self: the key buffer keeps the gate's own signal
        MODIFY(I0, 1);              // word 1 = the channel / reader channel, words 2, 3 the reader's state
        R1 = {N_IDX};
        COMP(R0, R1);
        IF GE JUMP zero;
{chain}
        JUMP gtr;                   // only index 1 is left
.section pm {B_LO:#x}
gtr:    R2 = 2;                     // index 1, Guitar: link 29, reader 0x2a94 ch 2 (both ADC halves)
        R3 = 27;
        R5 = {GTR:#x};
go:     R4 = DM({DSPID:#x});        // 0 on DSP0, 1 on DSP1 (stock, set at boot)
        R4 = PASS R4;
        IF NE JUMP dsp1;
        DM(0, I0) = R2;             // DSP0: the stock reader, its channel in word 1
        I12 = R5;
        M12 = 0;
        JUMP (M12, I12);
dsp1:   R2 = R2 + R3;               // DSP1: the stock link receive of that channel
        DM(0, I0) = R2;
        JUMP {RECV:#x};
zero:   R0 = 0;
        L2 = 0;
        LCNTR = 16, DO z1 UNTIL LCE;
z1:     DM(I2, 1) = R0;
        RTS (LR);
"""
# index -> (link channel on DSP1, DSP0 reader, its channel)
MAP = {1: (29, GTR, 2), 2: (33, AUX, 0), 3: (28, MIC, 0), **{4 + k: (24 + k, RET, k) for k in range(4)},
       8: (34, SPDIF, 0), 9: (35, SPDIF, 1), **{10 + k: (36 + k, USB, k) for k in range(8)}, 18: (30, VDI, 0),
       19: (31, VDI, 1)}
ST_T, OUT_T, ST_R, OUT_R = v1.ST_T, v1.OUT_T, v1.ST_R, v1.OUT_R
SKIP = {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x10, 0x1c, 0x2c}      # R0..R5, I0, I12, M12: InputTap's scratch


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "../build/floor2_stock.l6ia")
    pm, dm = load(path)
    secs, syms = sasm.assemble(SRC, "input_tap_v2.asm")
    code = {s.addr + k: w for s in secs for k, w in enumerate(s.words)}
    na = sum(1 for a in code if A_LO <= a < A_HI)
    nb = sum(1 for a in code if B_LO <= a < B_HI)
    assert na + nb == len(code), "code outside the two regions"
    assert syms["ITAP"] == A_LO and syms["GTR"] == B_LO
    pm2 = dict(pm)
    pm2.update(code)
    rnd = random.Random(15)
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
            mem[v1.CODEC + k] = rnd.randint(-amp, amp) & 0xffffffff
            mem[v1.USBB + k] = rnd.randint(-amp, amp) & 0xfffffffe
        mem[v1.USBB + 5] |= 1
        for k in range(32):
            mem[v1.SPD + k] = rnd.randint(-amp, amp) & 0xffffffff
            mem[v1.VAR + k] = rnd.randint(-amp, amp) & 0xffffffff
        for k in range(64 * 16):
            mem[v1.FRAME + k] = f2b(rnd.uniform(-1, 1))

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
    base.update({0xc74db: v1.CODEC, 0xc74dc: v1.USBB, 0xc7e9e: v1.SPD, 0xc7ea0: v1.VAR, 0xc74d3: v1.FRAME})
    idxs = list(range(-3, 40)) + [0x7fffffff, 0x80000000]
    n_self = 0
    for dsp in (0, 1):
        mem = dict(base)
        mem[DSPID] = dsp
        for ix in idxs:
            env_t, env_r = [0, 0], [0, 0]
            for cyc in range(4):
                fill(mem, loud=cyc in (1, 2))
                m_t = dict(mem)
                m_t.update({ST_T: ix & 0xffffffff, ST_T + 1: 0x5a5a5a5a, ST_T + 2: env_t[0], ST_T + 3: env_t[1]})
                m_t.update({OUT_T + k: f2b(-9.0) for k in range(16)})
                s_t, ws_t, n = run(syms["ITAP"], m_t, ST_T, OUT_T)
                got = [s_t.dm.get(OUT_T + k) for k in range(16)]
                env_t = [s_t.dm[ST_T + 2], s_t.dm[ST_T + 3]]
                tag = f"DSP{dsp} index {ix} cycle {cyc}"
                check(s_t.dm[ST_T] == ix & 0xffffffff, f"{tag}: the index word changed")
                signed = ix - (1 << 32) if ix & 0x80000000 else ix
                if signed <= 0:                                      # Self (and nonsense below it): nothing at all
                    check(not ws_t, f"{tag}: Self wrote {sorted(map(hex, ws_t))}")
                    n_self = max(n_self, n)
                    continue
                if ix not in MAP:
                    check(got == [0] * 16, f"{tag}: not silent")
                    check(ws_t <= set(range(OUT_T, OUT_T + 16)), f"{tag}: writes {sorted(map(hex, ws_t))}")
                    continue
                ch, rd, rch = MAP[ix]
                m_r = dict(mem)
                m_r.update({OUT_R + k: f2b(-9.0) for k in range(16)})
                if dsp == 1:
                    entry, rst = RECV, [ch]
                else:
                    entry, rst = rd, [rch] + env_r
                m_r.update({ST_R + k: v for k, v in enumerate(rst)})
                s_r, ws_r, _ = run(entry, m_r, ST_R, OUT_R)
                want = [s_r.dm.get(OUT_R + k) for k in range(16)]
                check(got == want, f"{tag}: output differs from the stock code")
                if dsp == 0:
                    env_r = [s_r.dm[ST_R + 1], s_r.dm[ST_R + 2]]
                    check(env_t == env_r, f"{tag}: reader state differs")
                diff = [hex(c) for c in range(128) if c not in SKIP and s_t.u[c] != s_r.u[c]
                        and not (0x10 <= c < 0x18 and s_t.u[c] - OUT_T == s_r.u[c] - OUT_R)
                        and not (0x40 <= c < 0x48 and (c - 0x40) in (0, 2))]
                check(not diff, f"{tag}: registers differ from the stock code: {diff}")
                rel_t = {a - OUT_T if OUT_T <= a < OUT_T + 16 else (a - ST_T + 0x1000 if ST_T <= a < ST_T + 4 else a)
                         for a in ws_t}
                rel_r = {a - OUT_R if OUT_R <= a < OUT_R + 16 else (a - ST_R + 0x1001 if ST_R <= a < ST_R + 3 else a)
                         for a in ws_r} | {0x1001}
                check(rel_t == rel_r, f"{tag}: writes {sorted(map(hex, rel_t))} vs stock {sorted(map(hex, rel_r))}")
    print(f"InputTap v2: {na} instructions at {A_LO:#x} (room {A_HI - A_LO}), {nb} at {B_LO:#x} (room {B_HI - B_LO}); "
          f"at most {n_max[0]} instructions a call, Self {n_self}")
    print("ALL PASS" if ok[0] else "SOME FAILED")
    return 0 if ok[0] else 1


if __name__ == "__main__":
    sys.exit(main())
