#!/usr/bin/env python3
"""ListenOut reading DSP0's Listen feed straight from DSP1's link frame (docs/GATE_KEY_PORT_PLAN.md, step 0).

GK14..GK33: DSP1 members 199 / 200 (Headphones Monitor's filler receives) copy link channels 2 / 3 into buffers
6 / 7, and ListenOut (member 238) reads them through I1. Here ListenOut reads channels 2 / 3 from the frame
itself (DM(0xc74d3) + 16 * ch, as the stock receive 0x8da35 does), so Key Listen needs no DSP1 receive members
and no Headphones Monitor.

Offline research only: runs GK33's ListenOut (stage_listen_route.SRC) with I1 = the stock receive's output of
channels 2 and 3, and the new ListenOut with only the frame, on the same memory; both must leave the same
memory and the same registers (but the scratch registers the new code uses). Builds nothing.

usage: sim_listen_frame_draft.py [stock.l6ia]
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim_input_tap_draft as v1  # noqa: E402
from sim_input_tap_draft import ssim, sasm, load  # noqa: E402
import stage_listen_route as rt  # noqa: E402
import stage_key_listen as kl  # noqa: E402

FRAME_PTR, RECV = 0xc74d3, v1.RECV
OLD = """        L1 = 0;
        M1 = 1;
        I12 = B12;"""
NEW = f"""        R5 = DM({FRAME_PTR:#x});   // DSP0's feed: link channels 2 (key) and 3 (flag) in DSP1's frame
        R3 = 32;
        R5 = R5 + R3;
        I1 = R5;
        L1 = 0;
        M1 = 1;
        I12 = B12;"""
assert rt.SRC.count(OLD) == 1
SRC_NEW = rt.SRC.replace(OLD, NEW)
SKIP = {0x03, 0x05, 0x11}                       # R3, R5, I1: the new code's scratch


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "../build/floor2_stock.l6ia")
    pm, dm = load(path)
    code = {}
    for name, src in (("old", rt.SRC), ("new", SRC_NEW)):
        (s,), syms = sasm.assemble(src, name + ".asm")
        assert s.addr == kl.DEAD_LO and s.addr + len(s.words) <= rt.KEEP_104, f"{name}: {len(s.words)} instructions"
        code[name] = ({s.addr + k: w for k, w in enumerate(s.words)}, syms, len(s.words))
    rnd = random.Random(16)
    f2b = ssim.f2b
    ok = [True]

    def check(cond, msg):
        if not cond:
            ok[0] = False
            print("FAIL", msg)

    def run(which, mem, entry_sym, state, i1):
        c, syms, _ = code[which]
        s = ssim.Sim()
        s.pm.update(pm)
        s.pm.update(c)
        s.dm.update(mem)
        for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)):
            s.set(0x20 + k, v)
        s.set(0x16, 0x9000)
        s.set(0x17, 0x9000)
        s.set(0x40, state)
        s.set(0x41, i1)
        s.set(0x42, 0x10200)
        n = s.call(syms[entry_sym], limit=20000)
        return s, n

    FEED = 0x10400
    n_max = 0
    for trial in range(60):
        mem = dict(dm)
        mem[FRAME_PTR] = v1.FRAME
        for k in range(64 * 16):
            mem[v1.FRAME + k] = f2b(rnd.uniform(-1, 1))
        for k in range(16):                     # channel 3 = DSP0's flags: some listening, some not
            mem[v1.FRAME + 48 + k] = f2b(rnd.choice((0.0, 1.0, 2.0, 0.49, 0.5)))
        for b in range(kl.SBUS_N):
            for k in range(kl.SBUS_W):
                mem[kl.SBUS + kl.SBUS_W * b + k] = f2b(rnd.uniform(-1, 1))
        for k in range(16):                     # bus 11's flag half: this DSP's own listening gates
            mem[kl.LBUS_A + 16 + k] = f2b(rnd.choice((0.0, 1.0, 0.3)))
        bus = rnd.choice((10, 10, 10, 2, 3, 4, 5))
        mem[rt.LOUT_A] = rnd.choice((1, 2, 3, 4))
        mem[0x10000] = bus
        # the old way: the stock receive of channels 2 and 3 into the feed buffer, as 199 / 200 do
        m_old = dict(mem)
        for ch, at in ((2, FEED), (3, FEED + 16)):
            m_old[0x10100] = ch
            sr = ssim.Sim()
            sr.pm.update(pm)
            sr.dm.update(m_old)
            for k, v in ((5, 0), (6, 1), (7, 0xffffffff), (13, 0), (14, 1), (15, 0xffffffff)):
                sr.set(0x20 + k, v)
            sr.set(0x40, 0x10100)
            sr.set(0x42, at)
            sr.call(RECV, limit=2000)
            m_old = dict(sr.dm)
        m_new = dict(mem)
        m_new.update({a: m_old[a] for a in range(FEED, FEED + 32)})     # same memory but for the code path
        m_new[0x10100] = m_old[0x10100]
        s_o, _ = run("old", m_old, "LO", 0x10000, FEED)
        s_n, n = run("new", m_new, "LO", 0x10000, 0x7777)              # I1 = garbage: the new code must not use it
        n_max = max(n_max, n)
        keys = set(s_o.dm) | set(s_n.dm)
        dmem = [hex(a) for a in keys if s_o.dm.get(a) != s_n.dm.get(a) and a != 0x10100]
        check(not dmem, f"trial {trial} bus {bus}: memory differs at {sorted(dmem)[:8]}")
        diff = [hex(c) for c in range(128) if c not in SKIP and s_o.u[c] != s_n.u[c] and c != 0x41]
        check(not diff, f"trial {trial} bus {bus}: registers differ {diff}")
    print(f"ListenOut: {code['old'][2]} -> {code['new'][2]} instructions (room {rt.KEEP_104 - kl.DEAD_LO}); "
          f"at most {n_max} a call")
    print("ALL PASS" if ok[0] else "SOME FAILED")
    return 0 if ok[0] else 1


if __name__ == "__main__":
    sys.exit(main())
