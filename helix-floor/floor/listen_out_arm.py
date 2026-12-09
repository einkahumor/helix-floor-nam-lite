"""Key Listen Output, the Global Setting (docs/KEY_LISTEN_OUTPUT.md, docs/KEY_LISTEN_TEST31.md, test build 31).

GK31 is the setting alone: it shows, turns, resets and is saved; nothing reads it yet (Listen stays on the phones).
Values (owner, 2026-12-01; Multi dropped): 1 Phones (default), 2 1/4", 3 XLR, 4 Digital.

The setting is main-store ID 74 (0x4a): empty label, no stock get / set call, stock limits an int 0..1 with default 1
(so a unit already holds 1 = Phones there), stored and saved like any setting (store write case 0x2814f8e4). The
same ID kept its value over a power-cycle and a stock boot on the HX Stomp (hxtra).

Patches (Entry 0, every stock byte checked first):
- Label: its empty 27-byte slot in the long-label table (0x28097c58 + 27 * 74) gets "Key Listen\\nOutput".
- Ins/Outs (section 0, table 0x280c3e2c, 6 knobs a page) page 3 knob 5 .. page 4 knob 2 (owner's layout,
  2026-12-01): Headphones Monitor, **Key Listen Output**, Digital Output | Digital Out Level, Sample Rate.
  Every reader of the table looks it up by page * 6 + knob (0x280c2cd8, 0x280c323c.., 0x280c3794, 0x280c3bb6).
- L, the limits fill 0x2814ea2c(record) (boot and reset): its first 10 bytes (`ldr r3,[r0,#4]; cmp.w r3,#0x17e;
  bge.w 0x2814f0f0`) become `movw ip; movt ip; bx ip` -> CAVE_L. ID 74: int, min 1, max 4, default 1 (value 1, as
  stock writes its default there), returns 0. Any other ID: the stock compare and branch, back at 0x2814ea36.
- F, the value formatter 0x280941c0(ID, record {type, value}, out, len) (the settings slot paint 0x280c2da4 and the
  model-database text path call it): its first 10 bytes (`push.w {r4-r8,sb,lr}; vpush {d8}; sub sp,#0x5c`) ->
  CAVE_F. ID 74 with an int value 1..4: memcpy(out, names[value - 1], min(len, SLOT = 32)), returns 0, as stock's list
  cases (Headphones Monitor) do. Anything else: the 10 bytes and on at 0x280941ca (a value outside 1..4 shows as
  stock shows ID 74: its number).
"""
import os
import struct

import listen_table_arm as lt
import listen_warn_arm as lw
import save_guard_arm as sg

ID = 74
NAMES_GK31, SLOT_GK31 = ("Phones", '1/4"', "XLR", "Digital"), 16                       # GK31..GK32L
NAMES_PLUS, SLOT_PLUS = ("Phones", 'Phones + 1/4"', "Phones + XLR", "Phones + Digital"), 32   # GK33 (`LISTEN_PLUS`):
# the key stays on the phones with every value (owner 2026-12-06), so the names say so; callers pass len 0x20 (the
# settings slot paint 0x280c2dee) or 0x11, both hold "Phones + Digital" and its 0


def configure(plus):
    global NAMES, SLOT
    NAMES, SLOT = (NAMES_PLUS, SLOT_PLUS) if plus else (NAMES_GK31, SLOT_GK31)


configure(bool(os.environ.get("LISTEN_PLUS")))
MIN, MAX, DEFAULT = 1, len(NAMES), 1
LABEL = b"Key Listen\nOutput"
LABELS, LABEL_LEN = 0x28097C58, 27
LABEL_VA = LABELS + LABEL_LEN * ID

TABLE = 0x280C3E2C                                       # Ins/Outs page table (halfword IDs, 6 a page)
EMPTY = 0x17E
STOCK_TABLE = (0x1F, 0x08, 0x20, 0x96, 0x9F, 0x99, 0, 1, 2, 3, 4, 5,
               0xA0, 0xA1, 0x9C, 0x9E, 0x06, 0xA4, 0x07, EMPTY, EMPTY, EMPTY, EMPTY, EMPTY)
NEW_TABLE = STOCK_TABLE[:16] + (ID, 0x06, 0xA4, 0x07) + (EMPTY,) * 4

LIMITS, LIMITS_ON, LIMITS_ERR = 0x2814EA2C, 0x2814EA36, 0x2814F0F0
FORMAT, FORMAT_ON = 0x280941C0, 0x280941CA
MEMCPY = 0x281564A4
STOCK = {LIMITS: bytes.fromhex("4368" "b3f5bf7f" "80f25d83"),      # ldr r3,[r0,#4]; cmp.w r3,#0x17e; bge.w
         FORMAT: bytes.fromhex("2de9f043" "2ded028b" "97b0")}       # push.w {r4-r8,sb,lr}; vpush {d8}; sub sp,#0x5c
IP = 12
NE, LT_, HI = 0x1, 0xB, 0x8
TYPE_INT = 2


def str_imm(rt, rn, off): assert off % 4 == 0 and off < 128; return sg._t16(0x6000 | off >> 2 << 6 | rn << 3 | rt)
def ldr_imm(rt, rn, off): assert off % 4 == 0 and off < 128; return sg._t16(0x6800 | off >> 2 << 6 | rn << 3 | rt)
def pop_r4(): return sg._t16(0xBC10)
def add_sp4(): return sg._t16(0xB001)


def names_bytes():
    out = b""
    for n in NAMES:
        raw = n.encode("ascii")
        assert len(raw) < SLOT
        out += raw.ljust(SLOT, b"\0")
    return out


def _program():
    a = lw.Asm()
    # ---- CAVE_L: the limits fill, r0 = the setting's record (ID at +4)
    a.label("L")
    a.raw(ldr_imm(3, 0, 4)); a.raw(sg.cmpi(3, ID)); a.bcc(NE, "Ls")
    a.raw(sg.movs(3, TYPE_INT)); a.raw(sg.movs(2, DEFAULT)); a.raw(sg.movs(1, MIN))
    for off, reg in ((0xC, 2), (0x14, 1), (0x24, 2)):                    # value, min, default
        a.raw(sg.strbw(3, 0, off - 4)); a.raw(str_imm(reg, 0, off))
    a.raw(sg.movs(1, MAX)); a.raw(sg.strbw(3, 0, 0x18)); a.raw(str_imm(1, 0, 0x1C))   # max
    a.raw(sg.movs(0, 0)); a.raw(lw.eg.bx(14))
    a.label("Ls")                                        # stock: cmp.w r3, #0x17e; bge.w error; else on
    a.raw(STOCK[LIMITS][2:6]); a.bcc(LT_, "Lc")
    a.ldr_lit(15, "l_err")
    a.label("Lc")
    a.ldr_lit(15, "l_on")
    # ---- CAVE_F: the formatter, r0 = ID, r1 = record {u8 type, u32 value}, r2 = out, r3 = len
    a.label("F")
    a.raw(sg.cmpi(0, ID)); a.bcc(NE, "T")
    a.raw(sg.push_r4_lr())
    a.raw(sg.ldrb(4, 1, 0)); a.raw(sg.cmpi(4, TYPE_INT)); a.bcc(NE, "P")
    a.raw(ldr_imm(4, 1, 4)); a.raw(lt.subsi(4, MIN)); a.raw(sg.cmpi(4, MAX - MIN)); a.bcc(HI, "P")
    a.raw(sg.mov(0, 2))
    a.raw(sg.cmpi(3, SLOT)); a.bcc(0x9, "K"); a.raw(sg.movs(3, SLOT))   # bls
    a.label("K")
    a.adr(1, "names")
    assert SLOT & (SLOT - 1) == 0
    for _ in range(SLOT.bit_length() - 1):               # r4 * SLOT
        a.raw(lt.add_reg(4, 4))
    a.raw(lt.add_reg(1, 4)); a.raw(sg.mov(2, 3))
    a.ldr_lit(3, "memcpy"); a.raw(sg.blx(3))             # memcpy(out, names[value - 1], min(len, SLOT))
    a.raw(sg.movs(0, 0)); a.raw(sg.pop_r4_pc())
    a.label("P")
    a.raw(pop_r4()); a.raw(add_sp4())                    # nothing called: lr is still the caller's
    a.label("T")                                         # the formatter's 10 stock bytes, then on
    a.raw(STOCK[FORMAT])
    a.ldr_lit(15, "f_on")
    a.word("l_err", LIMITS_ERR | 1)
    a.word("l_on", LIMITS_ON | 1)
    a.word("f_on", FORMAT_ON | 1)
    a.word("memcpy", MEMCPY | 1)
    nb = names_bytes()
    for k in range(0, len(nb), 4):
        a.word("names" if k == 0 else f"names_{k}", struct.unpack("<I", nb[k:k + 4])[0])
    return a


def offsets():
    a = _program()
    labels, pc = {}, 0
    for it in a.items:
        if it[0] == "label": labels[it[1]] = pc
        if it[0] == "word": labels[it[1]] = pc + (-pc) % 4
        pc += a._size(it, pc)
    return labels


def build():
    """-> (code, offset of CAVE_L, offset of CAVE_F) for a word-aligned base (position independent)."""
    o = offsets()
    return _program().assemble(0), o["L"], o["F"]


def _far(target):
    t = target | 1
    return sg.movw(IP, t & 0xFFFF) + sg.movt(IP, t >> 16) + lw.eg.bx(IP)


def site_patches(cave_l, cave_f):
    return {LIMITS: _far(cave_l), FORMAT: _far(cave_f),
            LABEL_VA: LABEL.ljust(LABEL_LEN, b"\0"),
            TABLE: struct.pack("<24H", *NEW_TABLE)}


def apply(im, put, log):
    for va, want in STOCK.items():
        assert im.rd(va, len(want)) == want, f"Listen Output site {va:#x} is not stock: {im.rd(va, len(want)).hex()}"
    assert im.rd(LABEL_VA, LABEL_LEN) == bytes(LABEL_LEN), "ID 74's label slot is not empty"
    assert im.rd(TABLE, 48) == struct.pack("<24H", *STOCK_TABLE), "the Ins/Outs page table is not stock"
    assert len(LABEL) < LABEL_LEN
    code, ol, of = build()
    va = put(code)
    assert va % 4 == 0 and _program().assemble(va) == code                 # position independent
    for site, b in site_patches(va + ol, va + of).items():
        im.wr(site, b)
    log.append(f"Key Listen Output (ID {ID}): {len(code)} B at {va:#x}; limits {LIMITS:#x} -> {va + ol:#x} "
               f"(int {MIN}..{MAX}, default {DEFAULT}), formatter {FORMAT:#x} -> {va + of:#x} ({', '.join(NAMES)}); "
               f"label {LABEL_VA:#x}; Ins/Outs page 3 knob 5")
    return va, ol, of


def verify(im, va, ol, of):
    code = build()[0]
    assert im.rd(va, len(code)) == code
    for site, b in site_patches(va + ol, va + of).items():
        assert im.rd(site, len(b)) == b
