"""Test build 32: Key Listen Output routing, the main-program part (listen_route_arm.py, hook R), in test_save_guard's
Thumb interpreter with stubs of every stock call.

R(event, ctx): hook K first, once, with the caller's r0 / r1; its r0 comes back. A pass counter: below PERIOD
nothing else. At PERIOD the counter restarts and: the settings get for ID 74 (no lock held); a failed get stops
there. Then, under the settings lock (taken once, released once, after every model call): HD2_AppDSP1 by selector 1,
its parameters enumerated until the name index is STRID, the current value read, and the value sent
({2, v}, v = ID 74's value, 1 for anything outside 1..4) only when it differs or can't be read. No model, no
parameter, an enumeration error: nothing sent. r4..r11 and sp come back; every call on an 8-byte-aligned stack."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listen_route_arm as lr  # noqa: E402
import test_save_guard as t  # noqa: E402

# pinned here, not taken from the module
LIT, GET, LOCK, UNLOCK, MUTEX = 0x280CE554, 0x28150828, 0x281567E0, 0x281569F8, 0x284E8098
MODEL, COUNT, ENUM, PGET, PSET = 0x28116710, 0x2811672C, 0x28116734, 0x281167D0, 0x281167BC
PERIOD, ID = 50, 74
CAVE_K = 0x1001F000
STRID = 4258
MODEL_V, EVENT, CTX, KRET = 0x284D1230, 0x20020000, 0x281B97CC, 0x13572468


def run(state, get=(0, 2, 2), model=MODEL_V, params=None, cur=(0, 2, 1), enum_fail_at=None, strid=STRID):
    """get / cur: (return, type, value). params: list of (name index, handle). -> (cpu, log)."""
    code, o_r, o_s, o_st = lr.build(CAVE_K, strid)
    c = t.Cpu()
    c.load(t.CAVE, code)
    c.w32(t.CAVE + o_st, state)
    regs = {k: 0x4000 + 0x19 * k for k in range(4, 12)}
    for k, v in regs.items():
        c.r[k] = v
    c.r[0], c.r[1] = EVENT, CTX
    c.r[13], c.r[14] = t.SP0, 0xDEADBEEF
    params = [(100 + k, 0x900 + k) for k in range(40)] + [(STRID, 0xABCD)] if params is None else params
    log = {"k": [], "get": [], "lock": [], "seq": [], "pset": []}
    held = [0]

    def ret(cpu, r0):
        for k in (1, 2, 3, 12):
            cpu.r[k] = 0x7C7C0000 + k
        cpu.r[0] = r0
        cpu.go(cpu.r[14])

    def k_hook(cpu):
        assert cpu.r[13] % 8 == 0 and not held[0]
        log["k"].append((cpu.r[0], cpu.r[1])); ret(cpu, KRET)

    def get_(cpu):
        assert cpu.r[13] % 8 == 0 and not held[0], "settings get under the lock"
        log["get"].append(cpu.r[0])
        rc, ty, v = get
        if rc >= 0:
            cpu.w8(cpu.r[1], ty); cpu.w32(cpu.r[1] + 4, v)
        ret(cpu, rc & 0xFFFFFFFF)

    def lock(cpu):
        assert cpu.r[13] % 8 == 0 and cpu.r[0] == MUTEX and not held[0]
        held[0] = 1; log["lock"].append("L"); ret(cpu, 0)

    def unlock(cpu):
        assert cpu.r[13] % 8 == 0 and cpu.r[0] == MUTEX and held[0]
        held[0] = 0; log["lock"].append("U"); ret(cpu, 0)

    def model_(cpu):
        assert held[0] and cpu.r[13] % 8 == 0 and cpu.r[1] == 1
        log["seq"].append("model"); ret(cpu, model)

    def count_(cpu):
        assert held[0] and cpu.r[1] == model
        log["seq"].append("count"); ret(cpu, len(params))

    def enum_(cpu):
        assert held[0] and cpu.r[13] % 8 == 0 and cpu.r[1] == model
        i = cpu.r[3]
        log["seq"].append(("enum", i))
        if enum_fail_at is not None and i == enum_fail_at:
            return ret(cpu, 0xFFFFFFFE)
        assert 0 <= i < len(params)
        name, h = params[i]
        info = cpu.r[2]
        for k in range(32):
            cpu.w8(info + k, 0xC5)
        cpu.w32(info + 8, name); cpu.w32(info + 0x10, h)
        ret(cpu, 0)

    def pget(cpu):
        assert held[0] and cpu.r[13] % 8 == 0 and cpu.r[1] == model
        log["seq"].append(("pget", cpu.r[2]))
        rc, ty, v = cur
        if rc >= 0:
            cpu.w8(cpu.r[3], ty); cpu.w32(cpu.r[3] + 4, v)
        ret(cpu, rc & 0xFFFFFFFF)

    def pset(cpu):
        assert held[0] and cpu.r[13] % 8 == 0 and cpu.r[1] == model
        log["pset"].append((cpu.r[2], cpu.r8(cpu.r[3]), cpu.r32(cpu.r[3] + 4)))
        ret(cpu, 0)

    for va, fn in ((CAVE_K, k_hook), (GET, get_), (LOCK, lock), (UNLOCK, unlock), (MODEL, model_), (COUNT, count_),
                   (ENUM, enum_), (PGET, pget), (PSET, pset)):
        c.stubs[va] = fn
    c.run(t.CAVE + o_r, 0xDEADBEEF & ~1, limit=20000)
    assert [c.r[k] for k in range(4, 12)] == list(regs.values()), "r4..r11 not restored"
    assert c.r[13] == t.SP0 and c.r[0] == KRET and log["k"] == [(EVENT, CTX)]
    assert not held[0], "the lock is still held"
    return c, log, c.r32(t.CAVE + o_st)


def main():
    ok = 0
    # below PERIOD: hook K only
    for st in (0, 1, PERIOD - 2):
        _, log, s = run(st)
        assert s == st + 1 and log["get"] == [] and log["lock"] == [], log
        ok += 1
    # at PERIOD: the setting reaches the parameter
    n = 41
    for v in (1, 2, 3, 4):
        _, log, s = run(PERIOD - 1, get=(0, 2, v), cur=(0, 2, 1 if v != 1 else 3))
        assert s == 0 and log["get"] == [ID] and log["lock"] == ["L", "U"]
        assert log["seq"] == ["model", "count"] + [("enum", i) for i in range(n)] + [("pget", 0xABCD)], log["seq"]
        assert log["pset"] == [(0xABCD, 2, v)], log["pset"]
        ok += 1
    # the same value: nothing sent
    _, log, _ = run(PERIOD - 1, get=(0, 2, 3), cur=(0, 2, 3))
    assert log["pset"] == [] and log["lock"] == ["L", "U"]
    ok += 1
    # outside 1..4: Phones
    for v in (0, 5, 0xFFFFFFFF, 0x80000000, 7):
        _, log, _ = run(PERIOD - 1, get=(0, 2, v), cur=(0, 2, 3))
        assert log["pset"] == [(0xABCD, 2, 1)], (v, log["pset"])
        ok += 1
    _, log, _ = run(PERIOD - 1, get=(0, 2, 0), cur=(0, 2, 1))
    assert log["pset"] == []
    ok += 1
    # the current value can't be read: sent anyway
    _, log, _ = run(PERIOD - 1, get=(0, 2, 4), cur=(-5, 0, 0))
    assert log["pset"] == [(0xABCD, 2, 4)]
    ok += 1
    # a failed settings get: no lock, nothing sent
    _, log, s = run(PERIOD - 1, get=(-3, 0, 0))
    assert s == 0 and log["lock"] == [] and log["seq"] == [] and log["pset"] == []
    ok += 1
    # no model: lock / unlock only
    _, log, _ = run(PERIOD - 1, model=0)
    assert log["lock"] == ["L", "U"] and log["seq"] == ["model"] and log["pset"] == []
    ok += 1
    # the parameter isn't there (a build without the DSP part, or the placeholder): nothing sent
    _, log, _ = run(PERIOD - 1, params=[(100 + k, k) for k in range(30)])
    assert log["pset"] == [] and log["seq"][-1] == ("enum", 29) and log["lock"] == ["L", "U"]
    ok += 1
    _, log, _ = run(PERIOD - 1, strid=lr.STRID_MAGIC)
    assert log["pset"] == [] and log["lock"] == ["L", "U"]
    ok += 1
    # no parameters at all
    _, log, _ = run(PERIOD - 1, params=[])
    assert log["seq"] == ["model", "count"] and log["pset"] == []
    ok += 1
    # an enumeration error stops the search
    _, log, _ = run(PERIOD - 1, enum_fail_at=3)
    assert log["seq"][-1] == ("enum", 3) and log["pset"] == [] and log["lock"] == ["L", "U"]
    ok += 1
    # the first parameter with the name wins
    _, log, _ = run(PERIOD - 1, get=(0, 2, 2), params=[(5, 1), (STRID, 0x77), (STRID, 0x88)])
    assert log["pset"] == [(0x77, 2, 2)]
    ok += 1
    # site patch and pinned constants
    code, o_r, o_s, o_st = lr.build(CAVE_K, STRID)
    assert lr.site_patches(t.CAVE + o_r) == {LIT: struct.pack("<I", (t.CAVE + o_r) | 1)}
    assert struct.unpack_from("<I", code, o_s)[0] == STRID and struct.unpack_from("<I", code, o_st)[0] == 0
    assert (lr.LIT, lr.GET, lr.LOCK, lr.UNLOCK, lr.MUTEX, lr.MODEL, lr.COUNT, lr.ENUM, lr.PGET, lr.PSET, lr.PERIOD,
            lr.ID) == (LIT, GET, LOCK, UNLOCK, MUTEX, MODEL, COUNT, ENUM, PGET, PSET, PERIOD, ID)
    ok += 1
    print(f"Key Listen Output routing (hook R): {ok} cases PASS (hook K first; every {PERIOD} passes ID {ID} -> "
          f"HD2_AppDSP1 keyListenOutput under the settings lock, only when it differs; 1 for values outside 1..4)")


if __name__ == "__main__":
    main()
