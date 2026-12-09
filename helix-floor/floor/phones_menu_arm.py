"""Headphones Monitor menu build, main-program part (docs/PHONES_MENU_PLAN.md).

The Global Settings value formatter shows setting 158 (Headphones Monitor) as `list + value * 20`,
with the list's address in one literal word. This module gives the new 8-entry list (slot 0 unused,
as stock) and the literal; stage_main.py puts the list in its seg0 cave and repoints the literal
when PHONES_MENU is set. No code changes.
"""
LIT = 0x28095260                  # literal loaded only by 0x28094ff6 (formatter case 158)
STOCK_LIST = 0x280999f4
SLOT = 20
STOCK_NAMES = ("Multi", "Multi", '1/4"', "XLR")
NAMES = ("Multi", "Multi", '1/4"', "XLR", "Multi+Ret 3/4", '1/4"+Ret 3/4', "XLR+Ret 3/4", "Return 3/4")
MAX_VALUE = len(NAMES) - 1        # 7


def slots(names):
    out = b""
    for n in names:
        raw = n.encode("ascii")
        assert len(raw) < SLOT, n
        out += raw.ljust(SLOT, b"\0")
    return out


STOCK_BYTES = slots(STOCK_NAMES)


def list_bytes():
    return slots(NAMES)


def apply(im, put, log):
    """stage_main's hook: `im` is its Image, `put` its cave allocator (returns the address)."""
    assert im.u32(LIT) == STOCK_LIST, f"{LIT:#x} is not the stock literal: {im.u32(LIT):#x}"
    assert im.rd(STOCK_LIST, len(STOCK_BYTES)) == STOCK_BYTES, "the stock Headphones Monitor list moved"
    va = put(list_bytes())
    im.wr(LIT, va.to_bytes(4, "little"))
    log.append(f"Headphones Monitor names: {len(NAMES)} x {SLOT} B at {va:#x}; literal {LIT:#x} -> {va:#x}")
    return va


def verify(im):
    va = im.u32(LIT)
    assert va != STOCK_LIST and im.rd(va, SLOT * len(NAMES)) == list_bytes(), "Headphones Monitor list not as built"
    return va
