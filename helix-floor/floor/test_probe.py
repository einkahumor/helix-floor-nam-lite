"""Test build 18's probes (save_guard_arm._probe in hooks A, B and C; docs/KEY_LISTEN_TEST18.md) in
test_save_guard's Thumb interpreter. Checks: each hook still does exactly what it does without probes (same body
bytes, same calling state: the stock-state asserts of test_save_guard / test_load_guard run unchanged); the five
probe characters at 0x280c4230 change as documented; nothing else in memory is written but the body, the probe
characters and the stack."""
import functools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_guard_arm as lg  # noqa: E402
import save_guard_arm as g  # noqa: E402
import test_load_guard as tl  # noqa: E402
import test_save_guard as t  # noqa: E402

PROBE = 0x280C4230          # the Global Settings tag "GK18....." + 4: pinned here, not taken from the module
TAG = 0x280C422C


def with_probe(fn, start, kind):
    """Run fn (a test_save_guard / test_load_guard runner) on probe builds; -> (fn's result, probe chars)."""
    cpus = []
    orig_cpu, orig_g, orig_l = t.Cpu, g.build, lg.build

    class Cpu(orig_cpu):
        def __init__(self):
            super().__init__()
            self.load(TAG, b"GK18" + start.encode())
            cpus.append(self)
    t.Cpu = Cpu
    g.build = functools.partial(orig_g, probe=True)
    lg.build = lambda mark=False: orig_l(mark, probe=True)
    try:
        res = fn()
    finally:
        t.Cpu, g.build, lg.build = orig_cpu, orig_g, orig_l
    c = cpus[-1]
    assert bytes(c.r8(TAG + k) for k in range(4)) == b"GK18", "the tag text itself changed"
    # nothing else written: every byte in memory is code, a site, the body / buffer, the tag or the stack
    code = {"A": g.build(True)[0], "B": g.build(True)[0], "C": lg.build(probe=True)[0]}[kind]
    for a, v in c.mem.items():
        if t.CAVE <= a < t.CAVE + len(code):
            assert v == code[a - t.CAVE], f"cave byte {a:#x} written"
        elif not (TAG <= a < TAG + 10 or t.SP0 - 64 <= a < t.SP0
                  or any(base <= a < base + 0x200 for base in (t.BODY_A, t.BUF_B, tl.BODY))
                  or any(s <= a < s + 18 for s in (g.SITE_A, g.SITE_B, lg.SITE_C))):
            raise AssertionError(f"write outside body / tag / stack at {a:#x}")
    return res, bytes(c.r8(PROBE + k) for k in range(5)).decode()


def main():
    ok = 0
    v8 = 0x36
    gate9, gate5 = t.gate(1), t.body(t.HG_PID, [-50, -60, 0.01, 0.01, 0])
    other = t.body(t.HG_PID + 1, [0] * 9 + [1])
    big = t.body(t.HG_PID | 0x100, [1] * 9, [2] * 9)
    # A (preset pack)
    for b, start, want, zero in [(other, ".....", "a....", False), (gate9, ".....", "A9...", True),
                                 (gate5, ".....", "A5...", False), (other, "A9...", "A9...", False),
                                 (gate9, "a....", "A9...", True), (big, ".....", "a....", False),
                                 (gate5, "A9c3b", "A5c3b", False), (other, "..CC.", "a.CC.", False)]:
        after, got = with_probe(lambda: t.run_a(b), start, "A")
        assert got == want, (start, got, want)
        if zero:
            t.expect_zeroed(b, after, v8)
        else:
            assert after == b
        ok += 1
    # B (block copy)
    for item, typ, start, want, zero in [(gate9, 6, ".....", "....B", True), (gate9, 5, ".....", "....b", False),
                                         (other, 6, ".....", "....b", False), (gate5, 6, "....b", "....B", False),
                                         (other, 6, "A9C9B", "A9C9B", False), (gate9, 0, "A9...", "A9..b", False)]:
        for res in (0, 0x122):
            (before, after), got = with_probe(lambda: t.run_b(item, res, typ), start, "B")
            assert got == want, (start, got, want)
            if zero:
                t.expect_zeroed(before, after, 5 + v8)
            else:
                assert after == before
            ok += 1
    # C (preset load)
    for b, start, want, zero in [(other, ".....", "..c..", False), (gate9, ".....", "..C9.", True),
                                 (gate5, ".....", "..C5.", False), (other, "..C9.", "..C9.", False),
                                 (big, "A9...", "A9c..", False), (gate9, "A9c.b", "A9C9b", True)]:
        for res in (0, 0xFFFFFFFF):
            after, got = with_probe(lambda: tl.run_c(b, res), start, "C")
            assert got == want, (start, got, want)
            if zero:
                t.expect_zeroed(b, after, v8)
            else:
                assert after == b
            ok += 1
    print(f"probes: {ok} cases PASS (tag {PROBE:#x}: A a/A + count, C c/C + count, B b/B)")


if __name__ == "__main__":
    main()
