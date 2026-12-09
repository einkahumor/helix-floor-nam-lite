"""Key Listen Output routing, the main-program part (docs/KEY_LISTEN_TEST32.md, test build 32).

GK31 made the Global Setting (main-store ID 74: 1 Phones, 2 1/4", 3 XLR, 4 Digital). GK32 gives HD2_AppDSP1 a
new int parameter, `keyListenOutput` (stage_listen_route.py: Entry 4 record, blob 2 map -> pid 2 of the DSP1 output
reads), and this hook keeps that parameter equal to ID 74.

R. The UI's class-3 tick literal 0x280ce554 (hook K since GK30: CAVE_K | 1) becomes CAVE_R | 1. CAVE_R(event, ctx):
   CAVE_K first (unchanged, so the stock countdown and the Listen warning run as in GK30), then count passes in
   STATE. Every PERIOD passes (~0.5 s):
     1. v = ID 74 through the stock settings get 0x28150828(74, rec) (it takes the settings lock itself); a failed
        get: nothing more. A value outside 1..4 is taken as 1 (Phones).
     2. Under the settings lock 0x284e8098 (0x281567e0 / 0x281569f8, as the I/O store's write and boot fill hold it
        around the same calls): model = 0x28116710(0, 1) (HD2_AppDSP1, selector 1); n = 0x2811672c(0, model);
        param i = 0..n-1 through 0x28116734(0, model, info, i) until info+8 (the name's string index) is
        STRID, `keyListenOutput`'s (stage_listen_route.py writes it over the placeholder); handle = info+0x10.
     3. Current value 0x281167d0(0, model, handle, cur); if it is v already: nothing. Else (or if the get failed)
        0x281167bc(0, model, handle, {2, v}), the I/O store's own send (0x2814f8a6).
   A model or parameter not there (boot, or a build without the DSP part): nothing, retried next period.
   So the DSP follows the setting within ~0.5 s of a change, after boot, and after anything that resets the model.
   The wrappers 0x281167xx ignore r0 (they pass r1.. on to the model API).

Stack: R uses 0x48 bytes (8-byte aligned); r4..r7 restored; CAVE_K's r0 returned.
"""
import struct

import clear_listen_arm as cl
import excl_guard_arm as eg
import listen_table_arm as lt
import listen_warn_arm as lw
import save_guard_arm as sg

LIT = lw.LIT                                                     # 0x280ce554, the class-3 tick literal
GET, LOCK, UNLOCK, MUTEX = 0x28150828, 0x281567E0, 0x281569F8, 0x284E8098
MODEL, COUNT, ENUM, PGET, PSET = 0x28116710, 0x2811672C, 0x28116734, 0x281167D0, 0x281167BC
ID, SEL, TYPE_INT = 74, 1, 2
MIN, MAX = 1, 4
PERIOD = 50                                                      # poll passes (>= 10 ms each): ~0.5 s
STRID_MAGIC = 0x4B4C4F55                                         # placeholder, replaced by stage_listen_route.py
STOCK = {GET: bytes.fromhex("b0f5bf7f"),                         # cmp.w r0, #0x17e
         MODEL: bytes.fromhex("0846" "40f091b9"),                # mov r0,r1; b.w 0x28156a38
         COUNT: bytes.fromhex("0846" "40f087b8"),                # mov r0,r1; b.w 0x28156840
         ENUM: bytes.fromhex("0846" "1146" "1a46" "40f029b9"),   # mov r0,r1; mov r1,r2; mov r2,r3; b.w 0x28156990
         PGET: bytes.fromhex("0846" "1146" "1a46" "40f017b9"),   # ... b.w 0x28156a08
         PSET: bytes.fromhex("0846" "1146" "1a46" "40f0edb9"),   # ... b.w 0x28156ba0
         LOCK: bytes.fromhex("5ff800f0"), UNLOCK: bytes.fromhex("5ff800f0")}   # ldr.w pc, [pc] (veneers)
FRAME = 0x34                                                     # + 20 pushed = 0x48
REC, CUR, INFO, RET = 0x00, 0x08, 0x10, 0x30                     # frame: {type, value} x 2, info (32), K's r0
assert INFO + 32 <= RET and RET + 4 <= FRAME and (FRAME + 20) % 8 == 0
EQ, NE, LO, LT, GE, LS = 0x0, 0x1, 0x3, 0xB, 0xA, 0x9


def _program(cave_k, strid):
    a = lw.Asm()
    a.label("R")
    a.raw(eg.push_r4_r7_lr()); a.raw(eg.sub_sp(FRAME))
    cl._call(a, "cave_k")                                 # hook K (stock tick + Listen warning), r0 / r1 as given
    a.raw(eg.str_sp(0, RET))
    a.adr(3, "state"); a.raw(lw.ldr0(0, 3)); a.raw(sg.addsi(0, 1)); a.raw(lw.str0(0, 3))
    a.raw(sg.cmpi(0, PERIOD)); a.bcc(LO, "out")
    a.raw(sg.movs(0, 0)); a.raw(lw.str0(0, 3))
    # 1. the setting
    a.raw(sg.movs(0, ID)); a.raw(eg.add_rd_sp(1, REC)); cl._call(a, "get")
    a.raw(sg.cmpi(0, 0)); a.bcc(LT, "out")
    a.raw(eg.ldr_sp(4, REC + 4))
    a.raw(sg.mov(0, 4)); a.raw(sg.cmpi(0, 0)); a.bcc(EQ, "phones")          # (subs would wrap: test 0 first)
    a.raw(lt.subsi(0, 1))                                                    # subs r0, #1
    a.raw(sg.cmpi(0, MAX - MIN)); a.bcc(LS, "have")
    a.label("phones")
    a.raw(sg.movs(4, MIN))
    a.label("have")
    # 2. the parameter, under the settings lock
    a.ldr_lit(0, "mutex"); cl._call(a, "lock")
    a.raw(sg.movs(0, 0)); a.raw(sg.movs(1, SEL)); cl._call(a, "model")
    a.raw(sg.mov(5, 0)); a.raw(sg.cmpi(0, 0)); a.bcc(EQ, "unlock")
    a.raw(sg.movs(0, 0)); a.raw(sg.mov(1, 5)); cl._call(a, "count")
    a.raw(sg.mov(6, 0)); a.raw(sg.movs(7, 0))
    a.label("next")
    a.raw(eg.cmp_reg(7, 6)); a.bcc(GE, "unlock")
    a.raw(sg.movs(0, 0)); a.raw(sg.mov(1, 5)); a.raw(eg.add_rd_sp(2, INFO)); a.raw(sg.mov(3, 7))
    cl._call(a, "enum")
    a.raw(sg.addsi(7, 1)); a.raw(sg.cmpi(0, 0)); a.bcc(LT, "unlock")
    a.raw(eg.ldr_sp(0, INFO + 8)); a.ldr_lit(1, "strid"); a.raw(eg.cmp_reg(0, 1)); a.bcc(NE, "next")
    # 3. its value: send only when it differs
    a.raw(sg.movs(0, 0)); a.raw(sg.mov(1, 5)); a.raw(eg.ldr_sp(2, INFO + 0x10)); a.raw(eg.add_rd_sp(3, CUR))
    cl._call(a, "pget")
    a.raw(sg.cmpi(0, 0)); a.bcc(LT, "send")
    a.raw(eg.ldr_sp(0, CUR + 4)); a.raw(eg.cmp_reg(0, 4)); a.bcc(EQ, "unlock")
    a.label("send")
    a.raw(sg.movs(0, TYPE_INT)); a.raw(eg.add_rd_sp(3, REC)); a.raw(eg.strb(0, 3, 0)); a.raw(eg.str_sp(4, REC + 4))
    a.raw(sg.movs(0, 0)); a.raw(sg.mov(1, 5)); a.raw(eg.ldr_sp(2, INFO + 0x10))
    cl._call(a, "pset")
    a.label("unlock")
    a.ldr_lit(0, "mutex"); cl._call(a, "unlock_fn")
    a.label("out")
    a.raw(eg.ldr_sp(0, RET))
    a.raw(eg.add_sp(FRAME)); a.raw(eg.pop_r4_r7_pc())
    for name, va in (("cave_k", cave_k), ("get", GET), ("lock", LOCK), ("unlock_fn", UNLOCK), ("model", MODEL),
                     ("count", COUNT), ("enum", ENUM), ("pget", PGET), ("pset", PSET)):
        a.word(name, va | 1)
    a.word("mutex", MUTEX)
    a.word("strid", strid)
    a.word("state", 0)
    return a


def _labels(a):
    labels, pc = {}, 0
    for it in a.items:
        if it[0] == "label": labels[it[1]] = pc
        if it[0] == "word": labels[it[1]] = pc + (-pc) % 4
        pc += a._size(it, pc)
    return labels


def offsets(cave_k=0x1001F000, strid=STRID_MAGIC):
    return _labels(_program(cave_k, strid))


def build(cave_k, strid=STRID_MAGIC):
    """-> (code, offset of CAVE_R, offset of the STRID word, offset of STATE) for a word-aligned base."""
    a = _program(cave_k, strid)
    o = _labels(a)
    return a.assemble(0), o["R"], o["strid"], o["state"]


def site_patches(cave_r):
    return {LIT: struct.pack("<I", cave_r | 1)}


def apply(im, put, log, cave_k):
    assert im.rd(LIT, 4) == struct.pack("<I", cave_k | 1), f"the tick literal is not hook K's: {im.rd(LIT, 4).hex()}"
    for va, want in STOCK.items():
        assert im.rd(va, len(want)) == want, f"Listen routing call {va:#x} is not stock: {im.rd(va, len(want)).hex()}"
    code, o_r, o_s, o_st = build(cave_k)
    va = put(code)
    assert va % 4 == 0 and _program(cave_k, STRID_MAGIC).assemble(va) == code       # position independent
    assert struct.unpack_from("<I", code, o_s)[0] == STRID_MAGIC and struct.unpack_from("<I", code, o_st)[0] == 0
    for site, b in site_patches(va + o_r).items():
        im.wr(site, b)
    log.append(f"Key Listen Output routing (hook R): {len(code)} B at {va:#x}; tick literal {LIT:#x} -> {va + o_r:#x} "
               f"(hook K {cave_k:#x} first), every {PERIOD} passes: ID {ID} -> HD2_AppDSP1 keyListenOutput; "
               f"string index placeholder at {va + o_s:#x}")
    return va, o_r, cave_k


def verify(im, va, o_r, cave_k, strid=None):
    """strid None: the placeholder (stage_main); else the patched index (stage_listen_route)."""
    code = build(cave_k, STRID_MAGIC if strid is None else strid)[0]
    assert im.rd(va, len(code)) == code
    for site, b in site_patches(va + o_r).items():
        assert im.rd(site, len(b)) == b
