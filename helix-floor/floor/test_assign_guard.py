"""Test build 26: the assignments guard (assign_guard_arm.py, hook S) in test_save_guard's Thumb interpreter: from the
patched start of the public set call 0x2813abdc through the cave, the Listen-model table (listen_table_arm FIND),
the trampoline (SET's 10 stock bytes) to a stub of the rest of SET at 0x2813abe6 (records the call, then runs SET's
real epilogue), and a stub of the block copy 0x281384b0 over made-up blocks 0..39.

Checks: SET runs exactly once, with the caller's handle, block and param reference, and its result comes back.
The value it gets is the caller's, except when the caller sets a block's own Listen index (from the table) to a
non-zero value: then it is Off (the caller's type byte, 4 zero bytes). Off values, other parameters, other
models, blocks with too few values, empty block numbers and non-block items pass unchanged. The caller's param and
value bytes are never written; r4..r11 and sp come back; the copy runs on an 8-byte-aligned stack."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assign_guard_arm as ag  # noqa: E402
import listen_table_arm as lt  # noqa: E402
import test_save_guard as t  # noqa: E402

SET, RESUME, COPY = 0x2813ABDC, 0x2813ABE6, 0x281384B0   # pinned here, not taken from the module
STOCK = bytes.fromhex("2de9f0430746" "85b00846")
RET = 0x28100000
HANDLE = 0x284C9000
PARAM, VALUE = 0x20020000, 0x20020100
LT_VA = 0x10013000


def item(typ, body):
    b = bytes([typ]) + b"\x11\x22\x33\x44" + body
    return (b + bytes(range(256)) * 2)[:0x122]


def model_item(pid, n, listen_at=None, on=0, typ=6):
    vals = [1] * n
    if listen_at is not None and listen_at < n:
        vals[listen_at] = on
    return item(typ, t.body(pid, vals, [2] * n))


def param(b=8, a=b"\xfd\xff\xff\xff", flag=0):
    return a + struct.pack("<I", b) + bytes([flag])


def run(models, block, prm, val, blocks, result=0):
    tcode, of, _, _ = lt.build(models)
    maxidx = max(i for _, _, i in models)
    code, os_ = ag.build(LT_VA + of, maxidx)
    c = t.Cpu()
    c.load(LT_VA, tcode)
    c.load(t.CAVE, code)
    for s, b in ag.site_patches(t.CAVE + os_).items():
        c.load(s, b)
    c.load(PARAM, prm); c.load(VALUE, val)
    regs = {k: 0x4000 + 0x19 * k for k in range(4, 12)}
    for k, v in regs.items():
        c.r[k] = v
    c.r[0], c.r[1], c.r[2], c.r[3] = HANDLE, block, PARAM, VALUE
    c.r[13], c.r[14] = t.SP0, RET | 1
    sets, copies = [], []

    def resume(cpu):                                   # inside SET after its prologue
        assert cpu.r[7] == HANDLE and cpu.r[0] == cpu.r[1], (hex(cpu.r[7]), cpu.r[0], cpu.r[1])
        sets.append((cpu.r[1], t.snapshot(cpu, cpu.r[2], 9), t.snapshot(cpu, cpu.r[3], 5)))
        for k in range(0, 10):
            cpu.r[k] = 0x5A5A0000 + k
        cpu.r[12] = 0x5A5A000C
        cpu.r[0] = result
        cpu.r[13] += 0x14                                 # SET's epilogue: add sp, #0x14; pop {r4-r9, pc}
        for k in (4, 5, 6, 7, 8, 9):
            cpu.r[k] = cpu.r32(cpu.r[13]); cpu.r[13] += 4
        pc = cpu.r32(cpu.r[13]); cpu.r[13] += 4
        cpu.go(pc)

    def copy(cpu):
        assert cpu.r[0] == HANDLE and cpu.r[3] == 0x122 and cpu.r[13] % 8 == 0
        n = cpu.r[1]
        copies.append(n)
        if n in blocks:
            cpu.load(cpu.r[2], blocks[n]); cpu.r[0] = 0
        else:
            cpu.r[0] = 0xFFFFFFD4                         # -44: no block there
        for k in (1, 2, 3, 12):
            cpu.r[k] = 0x7C7C0000 + k
        cpu.go(cpu.r[14])
    c.stubs[RESUME] = resume
    c.stubs[COPY] = copy
    c.run(SET, RET, limit=20000)
    assert c.r[0] == result, hex(c.r[0])
    assert c.r[13] == t.SP0 and [c.r[k] for k in range(4, 12)] == [regs[k] for k in range(4, 12)]
    assert t.snapshot(c, PARAM, 9) == prm and t.snapshot(c, VALUE, 5) == val
    assert len(sets) == 1 and sets[0][:2] == (block, prm), sets
    return sets[0][2], copies


def main():
    assert (ag.SET, ag.RESUME, ag.COPY) == (SET, RESUME, COPY) and ag.STOCK[SET] == STOCK
    ok = 0
    on_i, on_f, on_hi, off = (b"\x02\x01\x00\x00\x00", b"\x03\x00\x00\x80\x3f", b"\x02\x00\x00\x00\x01",
                              b"\x02\x00\x00\x00\x00")
    # 1. MODELS as built (Hard Gate Mono, Listen = 8)
    hg = lt.MODELS
    assert [(p, i) for _, p, i in hg] == [(122, 8)]
    blocks = {0: model_item(122, 9, 8, 0), 3: model_item(122, 9, 8, 1), 4: model_item(123, 9),
              6: model_item(122, 5), 8: model_item(122, 9, 8, 1, typ=7), 12: model_item(122, 12, 8, 1),
              13: model_item(122, 8)}
    for blk in (0, 3, 12):
        for prm in (param(), param(a=b"\x00\x01\x00\x00", flag=1), param(a=b"\xfe\xff\xff\xff")):
            for val in (on_i, on_f, on_hi):
                got, copies = run(hg, blk, prm, val, blocks, result=blk)
                assert got == val[:1] + bytes(4) and copies == [blk], (blk, prm, val, got)
                ok += 1
            got, copies = run(hg, blk, prm, off, blocks)              # Off passes, no copy needed
            assert got == off and copies == [], copies
            ok += 1
    for blk, prm, val in [
        (3, param(b=7), on_i), (3, param(b=9), on_i), (3, param(b=0x108), on_i), (3, param(b=0x10008), on_i),
        (3, param(b=0x1000008), on_i), (4, param(), on_i), (6, param(), on_i), (8, param(), on_i),
        (13, param(), on_i), (30, param(), on_i), (39, param(), on_f),
    ]:
        got, _ = run(hg, blk, prm, val, blocks, result=0xFFFFFFFE)
        assert got == val, (blk, prm, got)
        ok += 1
    # 2. several models: each block's own Listen index only
    many = [("a", 122, 8), ("b", 300, 12), ("c", 7, 3), ("d", 127, 8)]
    mb = {1: model_item(300, 13, 12, 1), 2: model_item(7, 4, 3, 1), 5: model_item(127, 9, 8, 1),
          9: model_item(300, 12), 10: model_item(122, 9, 8, 1)}
    for blk, b, hit in [(1, 12, True), (1, 8, False), (1, 3, False), (2, 3, True), (2, 8, False), (5, 8, True),
                        (5, 12, False), (9, 12, False), (10, 8, True), (10, 12, False), (10, 3, False)]:
        for val in (on_i, on_f):
            got, _ = run(many, blk, param(b=b), val, mb)
            assert got == (val[:1] + bytes(4) if hit else val), (blk, b, val, got)
            ok += 1
    got, copies = run(many, 1, param(b=13), on_i, mb)                 # above every Listen index: no copy
    assert got == on_i and copies == []
    ok += 1
    print(f"assignments guard: {ok} cases PASS (site {SET:#x} wrapped, trampoline -> {RESUME:#x}, copy {COPY:#x})")


if __name__ == "__main__":
    main()
