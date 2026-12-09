#!/usr/bin/env python3
"""Build stage E: the main program (Entry 0 only; its identical copy, Entry 1, stays stock).

- seg0 (local SRAM, 0x10000000 + 0x11870) grows into the cave from 0x10011870 (no code
  names it, no stack or heap there: floor-port-findings.md; the bootloader's view of a
  bigger seg0 needs the hardware test). The cave holds, in order: the guard HOOK
  (floor/arm_guards.py, fixed at 0x10011870), then the relocated tables.
- The stock budget check 0x28135070 jumps to HOOK (8 bytes).
- As upstream's add_model_entry0, with the Floor's addresses (no Table 2 "+5" pointer on
  the Floor): Table 1 + the NAM row (a free preset id), Table 2 + the NAM row (short name,
  8 parameters), every browser list holding Clarity relocated with a NAM item, and a new
  folder "NAM" under Amp (category 12) with one item.

usage: stage_main.py <in.l6ia> <out.l6ia>
"""
import struct
import sys

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upstream import TOOLS  # noqa: E402
sys.path.insert(0, TOOLS)
import l6ia  # noqa: E402
import patch_amp as pa  # noqa: E402
import arm_guards  # noqa: E402
import ir_title  # noqa: E402

E_MAIN, E_COPY, E_DB = 0, 1, 4
TAB1_BASE_PTRS = (0x28134D70, 0x28134DBC, 0x28134DD4, 0x28134EC8, 0x28134F80)
TAB1_END_PTR = 0x28134DB8
TAB1_CNT_INSN = 0x28134DC0
TAB1_CNT_M1_INSNS = (0x28134DA8, 0x28134E32, 0x28134EDA)
TAB2_BASE_PTR, TAB2_CNT_INSN = 0x280E027C, 0x280E01DC
BLIST_PTR_TAB, BLIST_CNT_TAB = 0x28134220, 0x28134350
SUBCAT_CNT, SUBCAT_NAMES = 0x28134480, 0x281344CC
CAVE, CAVE_END = 0x10011870, 0x10020000
SEG0 = (0x10000000, 0x11870)
# 2026-11-06: 2700 (~30%) was too low: the Floor meter reads ~37% a NAM call (55K of ~150K cycles),
# plus ~1% graph overhead (Stomp). Upstream calibrated ~100 units a 1% real, the 9,000 cap at ~95.7%
# real, and saw an overloaded DSP hang the UI/USB while audio plays on (the freezes seen on the test unit).
# 3800 refuses 2 NAMs on one path (7,600 + the ~1,500 an empty preset counts > 9,000), as the unit
# needs, and admits ~3,700 units of effects beside one. Floor calibration still to measure.
DSP_COST = int(os.environ.get("NAM_DSP_COST", "3600"))   # 11-07: measured ~35% a call on the unit (meter 52.8K of ~150K cycles)
NAME, DISPLAY, SHORT, FOLDER = 'HD2_AmpNAMLite', 'NAM A2 Lite', 'NAM A2 Lite', (12, 'NAM')
E555 = bool(os.environ.get("NAM_555"))     # EXPERIMENT build/EXPERIMENT-555: preset id 555, a Distortion-type item
XENO, XENO_PID = 'HD2_DistXenomorphFuzzMono', 555
# 555 variants (stock never pairs browser btype 1 with Table 2 class 2/3; hybrid did, and the unit dropped it):
#   hybrid: Xenomorph's item (btype 1) + Clarity's Table 2 row (category 16, class 2)   [failed 11-07]
#   amp:    Clarity's items (btype 17/18/33) + Clarity's row: the 380 build on preset id 555
#   fx:     Xenomorph's item + Xenomorph's row (category 4, class 0) + its model DB record (stage_model)
V555 = os.environ.get("NAM_555_VARIANT", "hybrid")
assert V555 in ("hybrid", "amp", "fx"), V555


def segments(e0):
    magic, size, icrc, ver, nsegs = struct.unpack_from('<5I', e0, 0)
    assert magic == 0x230B0C5E and size == len(e0), (hex(magic), size, len(e0))
    segs, off = [], 0x34
    for _ in range(nsegs):
        slen, dst, nxt = struct.unpack_from('<3I', e0, off)
        assert nxt == off + 12 + slen
        segs.append([off, off + 12, slen, dst, nxt])
        off = nxt
    return segs


class Image:
    def __init__(self, e0):
        self.b = bytearray(e0)
        self.segs = segments(self.b)

    def fo(self, va, n=4):
        for _, p, l, d, _ in self.segs:
            if d <= va and va + n <= d + l:
                return p + va - d
        raise SystemExit(f"{va:#x} not mapped")

    def rd(self, va, n):
        return bytes(self.b[self.fo(va, n): self.fo(va, n) + n])

    def wr(self, va, data):
        f = self.fo(va, len(data))
        self.b[f: f + len(data)] = data

    def u32(self, va):
        return struct.unpack('<I', self.rd(va, 4))[0]


def tables(im, src_ni, new_ni, n_params, xeno_ni=None):
    """The new Table 1, Table 2 and browser lists (upstream add_model_entry0's steps 1-3)."""
    log = []
    tab1 = im.u32(TAB1_BASE_PTRS[0])
    assert all(im.u32(p) == tab1 for p in TAB1_BASE_PTRS)
    rd_cnt, n1 = pa._decode_thumb_movw(im.rd(TAB1_CNT_INSN, 4))
    assert n1 == 823 and im.u32(TAB1_END_PTR) == tab1 + 12 * n1
    for a in TAB1_CNT_M1_INSNS:
        assert pa._decode_thumb_movw(im.rd(a, 4))[1] == n1 - 1
    t1 = bytearray(im.rd(tab1, 12 * n1))
    rows = [struct.unpack_from('<IHHI', t1, 12 * i) for i in range(n1)]
    assert new_ni not in [r[0] for r in rows]
    src = next(r for r in rows if r[0] == src_ni)
    free = sorted(set(range(1, 833)) - {r[1] for r in rows})
    pid = free[0]
    if E555:                                  # Xenomorph Fuzz Mono's row leaves Table 1 (its code stays)
        assert xeno_ni is not None and (xeno_ni, XENO_PID) in [(r[0], r[1]) for r in rows], "no Xenomorph row on 555"
        t1 = bytearray(b"".join(t1[12 * i: 12 * i + 12] for i, r in enumerate(rows) if r[1] != XENO_PID))
        pid = XENO_PID
        n1 -= 1
    t1 += struct.pack('<IHHI', new_ni, pid, 0, DSP_COST)
    log.append(f"Table 1: {n1} -> {n1 + 1} rows; NAM preset id {pid} (free: {free[:8]}...), DSP cost {DSP_COST} "
               f"(Clarity {src[3]})")
    tab2 = im.u32(TAB2_BASE_PTR)
    rd2, n2 = pa._decode_thumb_movw(im.rd(TAB2_CNT_INSN, 4))
    assert n2 == 823
    t2 = bytearray(im.rd(tab2, 44 * n2))
    row_ni = xeno_ni if E555 and V555 == "fx" else src_ni
    row = bytearray(next(t2[44 * i: 44 * i + 44] for i in range(n2) if struct.unpack_from('<I', t2, 44 * i)[0] == row_ni))
    struct.pack_into('<I', row, 0, new_ni)
    row[4:20] = SHORT.encode('latin1')[:16].ljust(16, b'\0')
    counts = struct.unpack_from('<3I', row, 24)
    assert len(set(counts)) == 1
    struct.pack_into('<3I', row, 24, n_params, n_params, n_params)
    t2 += row
    log.append(f"Table 2: {n2} -> {n2 + 1} rows (row from model {row_ni}: category {row[21]}, class {row[22]})")
    dname = DISPLAY.encode('latin1')[:25].ljust(26, b'\0')
    lists, folder_item = [], None
    for idx in range(pa.E0_BLIST_SLOTS):
        lp, lc = im.u32(BLIST_PTR_TAB + 4 * idx), im.u32(BLIST_CNT_TAB + 4 * idx)
        if not lp or not lc:
            continue
        raw = bytearray(im.rd(lp, 48 * lc))
        item = None
        for k in range(lc):
            bt, mi, ci, u12 = struct.unpack_from('<IIiH', raw, 48 * k)
            if E555 and mi == xeno_ni:
                item = bytearray(raw[48 * k: 48 * k + 48])
                struct.pack_into('<IIiH', item, 0, bt, new_ni, ci, pid if ci == -1 else u12)
                item[14:40] = dname
                struct.pack_into('<2I', item, 40, 1, 0)
                if folder_item is None and ci == -1 and V555 != "amp":
                    folder_item = bytes(item)
                lists.append((idx, lc - 1, bytes(raw[:48 * k] + raw[48 * k + 48:])))
                log.append(f"browser list ({idx // 4},{idx % 4}): Xenomorph item removed, {lc} -> {lc - 1} items" +
                           ("" if V555 == "amp" else f"; btype {bt} kept for the NAM item"))
                item = None
                break
            if (not E555 or V555 == "amp") and mi == src_ni:
                item = bytearray(raw[48 * k: 48 * k + 48])
                struct.pack_into('<IIiH', item, 0, bt, new_ni, ci, pid if ci == -1 else u12)
                item[14:40] = dname
                struct.pack_into('<2I', item, 40, 1, 0)
                break
        if item is None:
            continue
        if idx // 4 == FOLDER[0]:
            if folder_item is None and ci == -1:
                folder_item = bytes(item)
        else:
            lists.append((idx, lc + 1, bytes(raw + item)))
            log.append(f"browser list ({idx // 4},{idx % 4}): {lc} -> {lc + 1} items")
    cat, fname = FOLDER
    nsub = im.u32(SUBCAT_CNT + 4 * cat)
    fb = fname.encode('latin1')[:25].ljust(26, b'\0')
    assert nsub < 4 and not im.u32(BLIST_PTR_TAB + 4 * (4 * cat + nsub))
    assert not any(im.rd(SUBCAT_NAMES + 104 * cat + 26 * nsub, 26))
    assert folder_item is not None
    lists.append((4 * cat + nsub, 1, folder_item))
    log.append(f"new folder '{fname}' = subcategory {nsub} of category {cat}, 1 item")
    return pid, (rd_cnt, n1 + 1, bytes(t1)), (rd2, n2 + 1, bytes(t2)), lists, (cat, nsub, fb), log


def rename(im, names):
    """Real-gear names (names/names_map.csv via NAM_NAMES) in place in the stock Table 2 rows (16-byte short
    name) and browser items (26-byte name): {name index: name}. Text only; ids, presets and code unchanged."""
    tab2 = im.u32(TAB2_BASE_PTR)
    n2 = pa._decode_thumb_movw(im.rd(TAB2_CNT_INSN, 4))[1]
    t2 = it = 0
    for i in range(n2):
        ni = im.u32(tab2 + 44 * i)
        if ni in names:
            im.wr(tab2 + 44 * i + 4, names[ni].encode('ascii')[:16].ljust(16, b'\0'))
            t2 += 1
    for idx in range(pa.E0_BLIST_SLOTS):
        lp, lc = im.u32(BLIST_PTR_TAB + 4 * idx), im.u32(BLIST_CNT_TAB + 4 * idx)
        for k in range(lc if lp else 0):
            ni = im.u32(lp + 48 * k + 4)
            if ni in names:
                im.wr(lp + 48 * k + 14, names[ni].encode('ascii')[:25].ljust(26, b'\0'))
                it += 1
    return f"real names: {t2} Table 2 rows, {it} browser items renamed ({len(names)} models)"


def build_e0(e0, src_ni, new_ni, n_params, xeno_ni=None, names=None):
    im = Image(e0)
    name_log = rename(im, names) if names else None
    assert (im.segs[0][3], im.segs[0][2]) == SEG0, "seg0 is not the stock one"
    pid, (rd1, c1, t1), (rd2, c2, t2), lists, (cat, nsub, fb), log = tables(im, src_ni, new_ni, n_params, xeno_ni)
    if name_log:
        log.append(name_log)
    hook = arm_guards.build().assemble()
    assert arm_guards.CAVE == CAVE
    cave = bytearray(hook)
    cave += bytes((-len(cave)) & 3)

    def put(data):
        nonlocal cave
        va = CAVE + len(cave)
        cave += data
        cave += bytes((-len(cave)) & 3)
        return va

    a1, a2 = put(t1), put(t2)
    la = [(idx, cnt, put(raw)) for idx, cnt, raw in lists]
    title_base = CAVE + len(cave)
    # 555 amp: Model is knob 6, a float (ir_title knob_pids); hybrid/fx: the item is an effect, not CAT_AMP: no title
    tcode, ca, cb = (ir_title.build(title_base, [], [pid], 6) if E555 and V555 == "amp" else
                     ir_title.build(title_base, [] if E555 else [pid]))
    put(tcode)
    if os.environ.get("PHONES_MENU"):                  # Headphones Monitor names (phones_menu_arm.py)
        import phones_menu_arm
        phones_menu_arm.apply(im, put, log)
    listen_table, zero, find, maxidx = None, None, None, None
    if os.environ.get("LISTEN_TABLE"):                 # the Listen-model table (listen_table_arm.py, test build 25)
        import listen_table_arm
        listen_table = listen_table_arm.apply(im, put, log)
        find, zero = listen_table[0], listen_table[1]
        maxidx = max(i for _, i in listen_table_arm.rows_of())
    tbl = {} if zero is None else {"zero": zero}
    save_guard = None
    if os.environ.get("SAVE_GUARD"):                   # Key Listen save guard (save_guard_arm.py, test build 15)
        import save_guard_arm
        save_guard = save_guard_arm.apply(im, put, log, probe=bool(os.environ.get("HOOK_PROBE")),
                                          mark=bool(os.environ.get("SAVE_MARK")), **tbl)
    load_guard = None
    if os.environ.get("LOAD_GUARD"):                   # Key Listen load guard (load_guard_arm.py, test build 16)
        import load_guard_arm
        load_guard = load_guard_arm.apply(im, put, log, mark=bool(os.environ.get("LOAD_MARK")),
                                          probe=bool(os.environ.get("HOOK_PROBE")), **tbl)
    flow_guard = None
    if os.environ.get("FLOW_GUARD"):                   # Key Listen flow guard (flow_guard_arm.py, test build 20)
        import flow_guard_arm
        flow_guard = flow_guard_arm.apply(im, put, log, load=bool(os.environ.get("FLOW_LOAD")), **tbl)  # + hook E: build 21
    clip_guard = None
    if os.environ.get("CLIP_GUARD"):                   # Key Listen clipboard guard (clip_guard_arm.py, test build 22)
        import clip_guard_arm
        clip_guard = clip_guard_arm.apply(im, put, log, **tbl)
    excl_guard = None
    if os.environ.get("EXCL_GUARD"):                   # exclusive Key Listen (excl_guard_arm.py, test build 23)
        import excl_guard_arm
        excl_guard = excl_guard_arm.apply(im, put, log)
    notify_guard = None
    if os.environ.get("NOTIFY_GUARD"):                 # exclusive Key Listen on the change notify (notify_guard_arm.py, test build 24)
        import notify_guard_arm
        notify_guard = notify_guard_arm.apply(im, put, log, **({} if find is None else
                                                                {"find": find, "maxidx": maxidx}))
    assign_guard = None
    if os.environ.get("ASSIGN_GUARD"):                 # Key Listen assignments guard, hook S (assign_guard_arm.py, test build 26)
        import assign_guard_arm
        assert find is not None and not os.environ.get("EXCL_GUARD"), "hook S needs the table; hook G shares its site"
        assign_guard = assign_guard_arm.apply(im, put, log, find, maxidx)
    clear_listen = None
    if os.environ.get("CLEAR_LISTEN"):                 # Clear Listen, hooks I + J (clear_listen_arm.py, test build 27)
        import clear_listen_arm
        assert find is not None, "Clear Listen needs the Listen-model table"
        clear_listen = clear_listen_arm.apply(im, put, log, find)
        if os.environ.get("CLEAR_ALL_PANELS"):         # test build 29: every Action panel has page 2
            clear_listen_arm.apply_all_panels(im, log)
    listen_warn = None
    if os.environ.get("LISTEN_WARN"):                  # Key Listen warning, hook K (listen_warn_arm.py, test build 30)
        import listen_warn_arm
        assert find is not None and os.environ.get("CLEAR_LISTEN"), "the warning uses Clear Listen's scan and the table"
        listen_warn = listen_warn_arm.apply(im, put, log, find)
    listen_out = None
    if os.environ.get("LISTEN_OUT"):                   # Key Listen Output setting, ID 74 (listen_out_arm.py, test build 31)
        import listen_out_arm
        listen_out = listen_out_arm.apply(im, put, log)
    listen_route = None
    if os.environ.get("LISTEN_STORE"):                 # Key Listen Output routing, hook W (listen_store_arm.py, test build 32K)
        import listen_store_arm
        assert not os.environ.get("LISTEN_ROUTE") and listen_out is not None, "hook W replaces hook R; it sends ID 74"
        listen_route = ("W",) + listen_store_arm.apply(im, put, log, boot=bool(os.environ.get("LISTEN_BOOT")))  # + hook B (GK32L)
    assert not os.environ.get("LISTEN_BOOT") or os.environ.get("LISTEN_STORE"), "hook B rides with hook W"
    if os.environ.get("LISTEN_ROUTE"):                 # Key Listen Output routing, hook R (listen_route_arm.py, test build 32)
        import listen_route_arm
        assert listen_warn is not None and listen_out is not None, "hook R chains on hook K and sends ID 74"
        listen_route = listen_route_arm.apply(im, put, log, listen_warn[0] + listen_warn[1])
    assert CAVE + len(cave) <= CAVE_END, f"cave {len(cave)} bytes, room {CAVE_END - CAVE}"
    # pointers and counts (all in seg2: the file offsets don't move with seg0's growth... they do,
    # so everything is written before the cave is spliced in)
    for p in TAB1_BASE_PTRS:
        im.wr(p, struct.pack('<I', a1))
    im.wr(TAB1_END_PTR, struct.pack('<I', a1 + len(t1)))
    im.wr(TAB1_CNT_INSN, pa._encode_thumb_movw(rd1, c1))
    for a in TAB1_CNT_M1_INSNS:
        im.wr(a, pa._encode_thumb_movw(pa._decode_thumb_movw(im.rd(a, 4))[0], c1 - 1))
    im.wr(TAB2_BASE_PTR, struct.pack('<I', a2))
    im.wr(TAB2_CNT_INSN, pa._encode_thumb_movw(rd2, c2))
    for idx, cnt, va in la:
        im.wr(BLIST_PTR_TAB + 4 * idx, struct.pack('<I', va))
        im.wr(BLIST_CNT_TAB + 4 * idx, struct.pack('<I', cnt))
    im.wr(SUBCAT_CNT + 4 * cat, struct.pack('<I', nsub + 1))
    im.wr(SUBCAT_NAMES + 104 * cat + 26 * nsub, fb)
    stock_check = im.rd(arm_guards.TRAMP, 16)
    assert stock_check[:4] == bytes.fromhex("42f22830"), f"0x28135070 is not the stock budget check: {stock_check.hex()}"
    im.wr(arm_guards.TRAMP, arm_guards.tramp_bytes())
    for va, want in ir_title.STOCK.items():
        assert im.rd(va, len(want)) == want, f"title site {va:#x} is not stock: {im.rd(va, len(want)).hex()}"
    assert im.rd(ir_title.RELAY, 8) == ir_title.RELAY_BEFORE, "the relay's 8 bytes are not the old check's tail"
    for va, b in ir_title.site_patches(ca, cb).items():
        im.wr(va, b)
    # splice the cave after seg0's bytes and move every later segment
    b, segs = im.b, im.segs
    h0, p0, l0, d0, n0 = segs[0]
    out = bytearray(b[:n0]) + cave + b[n0:]
    delta = len(cave)
    struct.pack_into('<3I', out, h0, l0 + delta, d0, n0 + delta)
    for h, p, l, d, n in segs[1:]:
        struct.pack_into('<3I', out, h + delta, l, d, n + delta)
    struct.pack_into('<I', out, 4, len(out))
    out = l6ia.fix_internal_crcs(bytes(out))
    log.append(f"seg0 {l0:#x} -> {l0 + delta:#x} bytes (cave {CAVE:#x}..{CAVE + delta:#x}, "
               f"{CAVE_END - CAVE - delta} bytes left); Entry 0 {len(e0):#x} -> {len(out):#x}")
    log.append(f"guards: HOOK {len(hook)} bytes at {CAVE:#x}; 0x28135070 -> ldr.w pc, [pc] ; .word {CAVE | 1:#x}")
    log.append(f"IR-name title: caves {ca:#x} / {cb:#x} ({len(tcode)} B); sites {ir_title.SITE_A:#x}, "
               f"{ir_title.SITE_B:#x} (via relay {ir_title.RELAY:#x}) for preset id {pid}")
    log.append(f"tables at Table 1 {a1:#x}, Table 2 {a2:#x}, lists " + ", ".join(f"({i // 4},{i % 4}) {v:#x}" for i, _, v in la))
    return out, pid, log, (a1, a2, la, ca, cb, tcode, save_guard, load_guard, flow_guard, clip_guard, excl_guard, notify_guard,
                      listen_table, assign_guard, clear_listen, listen_warn, listen_out, listen_route)


def verify(e0, src_ni, new_ni, addrs, xeno_ni=None):
    """Read the result back: segments chain, pointers and counts, the new rows, and the guard
    code in the cave run through the guard tests' interpreter."""
    n_t1 = 823 if E555 else 824
    im = Image(e0)
    (a1, a2, la, ca, cb, tcode, save_guard, load_guard, flow_guard, clip_guard, excl_guard, notify_guard,
     listen_table, assign_guard, clear_listen, listen_warn, listen_out, listen_route) = addrs
    if os.environ.get("LISTEN_ROUTE"):                 # hook R holds the tick literal and calls hook K
        import listen_route_arm
        import listen_warn_arm
        listen_route_arm.verify(im, *listen_route)
        assert listen_route[2] == listen_warn[0] + listen_warn[1]
        code = listen_warn_arm.build(listen_warn[2])[0]
        assert im.rd(listen_warn[0], len(code)) == code, "hook K's code"
    elif os.environ.get("LISTEN_STORE"):               # hook W on the store write; the tick literal stays hook K's
        import listen_store_arm
        assert listen_route[0] == "W"
        assert listen_store_arm.verify(im, *listen_route[1:]) == bool(os.environ.get("LISTEN_BOOT")), "hook B"
        if os.environ.get("LISTEN_WARN"):
            import listen_warn_arm
            listen_warn_arm.verify(im, *listen_warn)
    else:
        assert listen_route is None
        if os.environ.get("LISTEN_WARN"):
            import listen_warn_arm
            listen_warn_arm.verify(im, *listen_warn)
    if not os.environ.get("LISTEN_WARN"):
        assert listen_warn is None
    if os.environ.get("LISTEN_OUT"):
        import listen_out_arm
        listen_out_arm.verify(im, *listen_out)
    else:
        assert listen_out is None
    if os.environ.get("CLEAR_LISTEN"):
        import clear_listen_arm
        clear_listen_arm.verify(im, *clear_listen)
        if os.environ.get("CLEAR_ALL_PANELS"):
            clear_listen_arm.verify_all_panels(im)
    else:
        assert clear_listen is None
    if os.environ.get("ASSIGN_GUARD"):
        import assign_guard_arm
        assign_guard_arm.verify(im, *assign_guard)
    else:
        assert assign_guard is None
    if os.environ.get("LISTEN_TABLE"):
        import listen_table_arm
        listen_table_arm.verify(im, *listen_table)
    else:
        assert listen_table is None
    for va, b in ir_title.site_patches(ca, cb).items():
        assert im.rd(va, len(b)) == b
    assert im.rd(ca, len(tcode)) == tcode
    assert all(im.u32(p) == a1 for p in TAB1_BASE_PTRS)
    assert pa._decode_thumb_movw(im.rd(TAB1_CNT_INSN, 4))[1] == n_t1 and im.u32(TAB1_END_PTR) == a1 + 12 * n_t1
    assert im.u32(TAB2_BASE_PTR) == a2 and pa._decode_thumb_movw(im.rd(TAB2_CNT_INSN, 4))[1] == 824
    assert struct.unpack_from('<I', im.rd(a1 + 12 * (n_t1 - 1), 12))[0] == new_ni
    assert struct.unpack_from('<I', im.rd(a2 + 44 * 823, 44))[0] == new_ni
    for idx, cnt, va in la:
        assert im.u32(BLIST_PTR_TAB + 4 * idx) == va and im.u32(BLIST_CNT_TAB + 4 * idx) == cnt
        mis = [struct.unpack_from('<I', im.rd(va + 48 * k, 48), 4)[0] for k in range(cnt)]
        if E555:                                       # (the Distortion list lost Xenomorph; NAM is in the folder)
            assert xeno_ni not in mis and (new_ni in mis or idx // 4 == 2)
        else:
            assert mis[-1] == new_ni
    if E555:
        pids = [struct.unpack_from('<IHHI', im.rd(a1 + 12 * i, 12))[1] for i in range(n_t1)]
        assert pids.count(XENO_PID) == 1 and pids[-1] == XENO_PID
        assert any(idx // 4 == FOLDER[0] and new_ni in [struct.unpack_from('<I', im.rd(va + 48 * k, 48), 4)[0]
                                                         for k in range(cnt)] for idx, cnt, va in la)
    assert im.rd(arm_guards.TRAMP, 8) == arm_guards.tramp_bytes()
    assert im.rd(CAVE, len(arm_guards.build().assemble())) == arm_guards.build().assemble()
    if os.environ.get("PHONES_MENU"):
        import phones_menu_arm
        phones_menu_arm.verify(im)
    if os.environ.get("SAVE_GUARD"):
        import save_guard_arm
        save_guard_arm.verify(im, *save_guard)
    else:
        assert save_guard is None
    if os.environ.get("LOAD_GUARD"):
        import load_guard_arm
        load_guard_arm.verify(im, *load_guard)
    else:
        assert load_guard is None
    if os.environ.get("FLOW_GUARD"):
        import flow_guard_arm
        flow_guard_arm.verify(im, *flow_guard)
    else:
        assert flow_guard is None
    if os.environ.get("CLIP_GUARD"):
        import clip_guard_arm
        clip_guard_arm.verify(im, *clip_guard)
    else:
        assert clip_guard is None
    if os.environ.get("EXCL_GUARD"):
        import excl_guard_arm
        excl_guard_arm.verify(im, *excl_guard)
    else:
        assert excl_guard is None
    if os.environ.get("NOTIFY_GUARD"):
        import notify_guard_arm
        notify_guard_arm.verify(im, *notify_guard)
    else:
        assert notify_guard is None
    return "read back: pointers, counts, new rows, trampoline and HOOK bytes as built"


def main():
    src, out = sys.argv[1], sys.argv[2]
    data, _ = pa.load_l6ia_from_any(src)
    db = pa.parse_entry3_full(pa.get_entry_swapped(data, E_DB))
    src_ni = pa.find_model(db, 'HD2_AmpLine6Clarity')['words'][2]
    nam = pa.find_model(db, NAME)
    assert nam['name'] == NAME, "run stage_model first"
    new_ni, n_params = nam['words'][2], len(nam['params'])
    e0 = pa.get_entry_swapped(data, E_MAIN)
    assert e0 == pa.get_entry_swapped(data, E_COPY), "Entries 0 and 1 are not identical"
    xeno_ni = pa.find_model(db, XENO)['words'][2] if E555 else None
    names = None
    if os.environ.get("NAM_NAMES"):                 # real-gear names (names/draft_names.py -> names_map.csv)
        import csv
        names = {pa.find_model(db, r['internal'])['words'][2]: r['real_name']
                 for r in csv.DictReader(open(os.environ["NAM_NAMES"], encoding='utf-8'))}
        assert all(len(v) <= 16 and v.isascii() for v in names.values())
    new0, pid, log, addrs = build_e0(e0, src_ni, new_ni, n_params, xeno_ni, names)
    msg = verify(new0, src_ni, new_ni, addrs, xeno_ni)
    # Entry 1 stays stock: on the Floor the app itself runs update mode ("Entered Update Mode!"),
    # so an untouched copy may be the way back if the patched one fails; it also shows which copy runs.
    img, _, _ = l6ia.rebuild_archive(data, {E_MAIN: new0})
    assert pa.get_entry_swapped(img, E_COPY) == e0, "Entry 1 changed"
    open(out, 'wb').write(img)
    for line in log + [msg]:
        print(line)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
