"""Test build 31: Key Listen Output, the setting (listen_out_arm.py) in test_save_guard's Thumb interpreter.

L (the limits fill 0x2814ea2c(record)): ID 74 -> int 1..4, default 1, value 1, returns 0 to the caller; any other ID
reaches the stock compare with r0 / r3 / sp / lr as the stock entry would have them (r3 = the ID).
F (the formatter 0x280941c0(ID, record, out, len)): ID 74 with an int 1..4 -> memcpy(out, its name, min(len, 16; 32 with LISTEN_PLUS)),
0 returned, r4 / sp restored; anything else reaches the formatter's 10 stock bytes with r0..r3, sp and lr untouched.
The site patches, the label, the page table and the constants are pinned here, not taken from the module."""
import os
import struct
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listen_out_arm as lo  # noqa: E402
import test_save_guard as t  # noqa: E402

ID, MEMCPY = 74, 0x281564A4
LIMITS, LIMITS_ON, LIMITS_ERR = 0x2814EA2C, 0x2814EA36, 0x2814F0F0
FORMAT, FORMAT_ON = 0x280941C0, 0x280941CA
CONFIGS = {False: ((b"Phones", b'1/4"', b"XLR", b"Digital"), 16),                          # GK31..GK32L
           True: ((b"Phones", b'Phones + 1/4"', b"Phones + XLR", b"Phones + Digital"), 32)}   # GK33, LISTEN_PLUS
LABEL_VA = 0x28097C58 + 27 * ID
TABLE = 0x280C3E2C
PAGE3_4 = (0xA0, 0xA1, 0x9C, 0x9E, ID, 0x06, 0xA4, 0x07, 0x17E, 0x17E, 0x17E, 0x17E)
REC, OUT, LR = 0x20020000, 0x20021000, 0x28123457


def cpu():
    code, ol, of = lo.build()
    c = t.Cpu()
    c.load(t.CAVE, code)
    return c, ol, of


def limits(idn):
    c, ol, _ = cpu()
    c.load(REC, bytes(0x28))
    c.w32(REC + 4, idn)
    c.r[0], c.r[13], c.r[14] = REC, t.SP0, LR
    regs = {k: 0x5000 + k for k in range(4, 12)}
    for k, v in regs.items():
        c.r[k] = v
    hit = []
    c.stubs[t.CAVE + lo.offsets()["Ls"]] = lambda cpu: (hit.append((cpu.r[0], cpu.r[3], cpu.r[13], cpu.r[14])),
                                                       cpu.go(LR))
    c.run(t.CAVE + ol, LR & ~1, limit=200)
    assert [c.r[k] for k in range(4, 12)] == list(regs.values())
    return c, hit


def fmt(idn, typ, val, ln):
    c, _, of = cpu()
    c.load(REC, bytes([typ]) + bytes(3) + struct.pack("<I", val))
    c.load(OUT, b"\xee" * 0x40)
    c.r[0], c.r[1], c.r[2], c.r[3] = idn, REC, OUT, ln
    c.r[13], c.r[14] = t.SP0, LR
    regs = {k: 0x6000 + k for k in range(4, 12)}
    for k, v in regs.items():
        c.r[k] = v
    log = {"memcpy": [], "stock": []}

    def memcpy(cpu):
        assert cpu.r[13] % 8 == 0
        d, s, n = cpu.r[0], cpu.r[1], cpu.r[2]
        log["memcpy"].append((d, n))
        cpu.load(d, bytes(cpu.r8(s + k) for k in range(n)))
        for k in (1, 2, 3, 12):
            cpu.r[k] = 0x7C7C0000 + k
        cpu.r[0] = d
        cpu.go(cpu.r[14])

    def stock(cpu):
        log["stock"].append(tuple(cpu.r[k] for k in (0, 1, 2, 3, 13, 14)))
        cpu.go(LR)
    c.stubs[MEMCPY] = memcpy
    c.stubs[t.CAVE + lo.offsets()["T"]] = stock
    c.run(t.CAVE + of, LR & ~1, limit=200)
    assert [c.r[k] for k in range(4, 12)] == list(regs.values())
    return c, log


def main():
    for plus in (False, True):
        run(plus)
    lo.configure(bool(os.environ.get("LISTEN_PLUS")))


def run(plus):
    global NAMES, SLOT
    lo.configure(plus)
    NAMES, SLOT = CONFIGS[plus]
    ok = 0
    # ---- L: ID 74's limits
    c, hit = limits(ID)
    assert hit == [] and c.r[0] == 0 and c.r[13] == t.SP0
    rec = bytes(c.r8(REC + k) for k in range(0x28))
    want = {8: 2, 0xC: 1, 0x10: 2, 0x14: 1, 0x18: 2, 0x1C: 4, 0x20: 2, 0x24: 1}
    for off, v in want.items():
        got = rec[off] if off in (8, 0x10, 0x18, 0x20) else struct.unpack_from("<I", rec, off)[0]
        assert got == v, (hex(off), got, v)
    ok += 1
    # ---- L: other IDs reach the stock compare unchanged
    for idn in (0, 7, 73, 75, 0x9E, 0x17D, 0x17E, 0x200):
        c, hit = limits(idn)
        assert hit == [(REC, idn, t.SP0, LR)], hit
        ok += 1
    # the stock compare's tail: cmp.w r3, #0x17e; blt -> 0x2814ea36; else -> 0x2814f0f0
    code, ol, of = lo.build()
    o = lo.offsets()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB); md.detail = True
    ins = list(md.disasm(code[o["Ls"]:o["F"]], t.CAVE + o["Ls"]))
    txt = [f"{i.mnemonic} {i.op_str}" for i in ins]
    assert txt[0] == "cmp.w r3, #0x17e" and txt[1].startswith("blt ") and txt[2].startswith("ldr.w pc"), txt
    assert int(txt[1].split("#")[1], 16) == t.CAVE + o["Lc"] and txt[3].startswith("ldr.w pc"), txt
    lit = lambda i: struct.unpack_from("<I", code, ((i.address + 4) & ~3) + i.operands[1].mem.disp - t.CAVE)[0]
    assert lit(ins[2]) == LIMITS_ERR | 1 and lit(ins[3]) == LIMITS_ON | 1
    ok += 1
    # ---- F: the names
    for v, name in enumerate(NAMES, 1):
        for ln in (0x40, 0x20, 0x14, 0x11, 16, 8, 1):
            c, log = fmt(ID, 2, v, ln)
            n = min(ln, SLOT)
            assert log["stock"] == [] and log["memcpy"] == [(OUT, n)] and c.r[0] == 0 and c.r[13] == t.SP0, log
            got = bytes(c.r8(OUT + k) for k in range(0x40))
            assert got == name.ljust(SLOT, b"\0")[:n] + b"\xee" * (0x40 - n), got
            if ln >= 0x11:
                assert name + b"\0" == got[:len(name) + 1], "not terminated"
            ok += 1
    # ---- F: everything else goes to the stock formatter untouched
    for idn, typ, v in ((ID, 2, 0), (ID, 2, 5), (ID, 2, 0xFFFFFFFF), (ID, 3, 2), (ID, 1, 1), (73, 2, 1),
                        (75, 2, 1), (0x9E, 2, 1), (0, 2, 1), (0x14A, 2, 1)):
        c, log = fmt(idn, typ, v, 0x20)
        assert log["memcpy"] == [] and log["stock"] == [(idn, REC, OUT, 0x20, t.SP0, LR)], (idn, typ, v, log)
        ok += 1
    # the formatter's tail: the 10 stock bytes, then ldr.w pc, =0x280941cb
    tail = code[o["T"]:o["T"] + 10]
    assert tail == bytes.fromhex("2de9f0432ded028b97b0")
    i = next(md.disasm(code[o["T"] + 10:o["T"] + 14], t.CAVE + o["T"] + 10))
    assert f"{i.mnemonic}" == "ldr.w" and i.op_str.startswith("pc") and lit(i) == FORMAT_ON | 1
    ok += 1
    # ---- site patches, label, page table
    sp = lo.site_patches(t.CAVE + ol, t.CAVE + of)
    assert set(sp) == {LIMITS, FORMAT, LABEL_VA, TABLE}
    for site, cave in ((LIMITS, t.CAVE + ol), (FORMAT, t.CAVE + of)):
        ins = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(sp[site], site)]
        assert ins == [f"movw ip, #{(cave | 1) & 0xFFFF:#x}", f"movt ip, #{(cave | 1) >> 16:#x}", "bx ip"], ins
        assert len(sp[site]) == 10
    assert sp[LABEL_VA] == b"Key Listen\nOutput".ljust(27, b"\0")
    assert struct.unpack("<24H", sp[TABLE])[12:] == PAGE3_4
    assert struct.unpack("<24H", sp[TABLE])[:12] == (0x1F, 0x08, 0x20, 0x96, 0x9F, 0x99, 0, 1, 2, 3, 4, 5)
    ok += 1
    assert (lo.ID, lo.LIMITS, lo.LIMITS_ON, lo.LIMITS_ERR, lo.FORMAT, lo.FORMAT_ON, lo.MEMCPY, lo.TABLE) == \
        (ID, LIMITS, LIMITS_ON, LIMITS_ERR, FORMAT, FORMAT_ON, MEMCPY, TABLE)
    assert tuple(n.encode() for n in lo.NAMES) == NAMES
    ok += 1
    print(f"Key Listen Output{' (LISTEN_PLUS)' if plus else ''}: {ok} cases PASS ({len(lo.build()[0])} B; ID {ID}: limits int 1..4 default 1, names "
          f"{', '.join(n.decode() for n in NAMES)}; other IDs and values to the stock code untouched; "
          f"Ins/Outs page 3 knob 5)")


if __name__ == "__main__":
    main()
