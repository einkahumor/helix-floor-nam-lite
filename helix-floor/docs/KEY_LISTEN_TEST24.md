# Test build 24: exclusive Key Listen on the change notify (hook H)

Status: **PASSED on the unit 2026-11-28** (owner: "All pass": every step below, so exclusive Listen works: Listen On
in one Hard Gate turns it Off in the others, the knobs follow). GK24 is the new reference / recovery build.
Built 2026-11-27. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --tag GK24` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY24_TEST_GK24.hxf`, MD5 `59f79afe114283249c92f4a1bfe8c880`
(log `build/build_gk24.log`). Code: `floor/notify_guard_arm.py`, test `floor/test_notify_guard.py`.
Research: [KEY_LISTEN_EXCLUSIVE.md](KEY_LISTEN_EXCLUSIVE.md) ("GK23 failed: why").

Why: plan step 4 (KEY_LISTEN_PLAN.md): turning Key Listen On in one block turns it Off in every other block.
GK23's hook G did nothing on the unit: the block edit screen sets values through `0x2814b134`, not the public set
call G wrapped. Every change path ends in HelixCore's change notify, so hook H sits there.

## What changed from build 22 (GK22)

Only the main program (Entry 0, ARM): one more hook. Hooks A..F unchanged; hook G (GK23) is **not** in this build.

| Hook | Site | Covers | What it does |
|---|---|---|---|
| H | `0x2813ba7c`, the start of HelixCore's change notify (`push.w {r4-r8, lr}; mov r5, r0; add.w r0, r0, #0x4000`) | every value change that really changed something: the block edit screen (`0x2814b134`, `0x2814aca8`, `0x2814a3dc`), the public set call (Command Center, snapshots, USB editor, pedal edit), the queued / controller loop `0x2813f74c` | runs the stock notify first (a trampoline in the cave runs the 10 stock bytes and continues at `0x2813ba86`); if the change set parameter 8 (Key Listen) of a Hard Gate Mono with 9+ values to non-zero: for every other block 0..39 that is a Hard Gate Mono with 9+ values and has Listen On, the setter `0x2813f3f4` with value Off, then the stock notify for it (so the screen and the DSP follow) |

10 bytes rewritten at the site (stock bytes checked; nothing branches into them; every caller calls the start),
332 bytes of new code after hook F in the seg0 cave. No locking: notify runs with HelixCore's lock as its caller
holds it. Blocks are resolved as `0x28137944` does (`0x2813e2e4` if `core+0x5331` = 1, else `0x2813dfb8`, then
`0x2813e578`) and tested with the lock-free item writer `0x2814019c`. It can only ever turn Listen **Off**.

Parameter number 8 = Key Listen is confirmed offline (the getter indexes value records with B, 0-based).

Checks: the Thumb interpreter runs hook H from the patched site through the cave and the trampoline to a stub of
the rest of notify (its real `pop {r4-r8, pc}`), with stubs of both resolvers, `0x2813e500`, `0x2813e578`, the item
writer, the getter and the setter over made-up blocks 0..39 with a Listen state each (`test_notify_guard.py`, 74
cases): other parameters (7, 9, 0x108), Off values, non-gate blocks, empty positions, block numbers > 39 set
nothing; Listen On (int, float; any A, flag) sets Off on exactly the other Hard Gate Mono blocks with Listen On, each
followed by a notify of it, in block order; gates already Off get no set; a failed set gets no notify; a block that
doesn't resolve is skipped; the resolver follows `core+0x5331`; the caller's result, param and value come back
unchanged; r4..r11 and sp restored; every call gets an 8-byte-aligned stack. Mutation check: a wrong parameter
number, block count, flag offset, resume / getter / setter / copy / resolver addresses, frame overlaps, preset id,
value count or item type fails it. GK15..GK23 tests still pass (save 42, load 54, flow 27, clip 66, excl 38).
Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, guard /
IR-title tests; model_blob 861 of 862 as known).

Offline vs GK22: only Entry 0 differs. By address: seg0 only grows (+332 B, hook H at `0x1001f460` after hook F;
hooks D, E, F keep their addresses and bytes); the main program differs only in the tag digit (`0x280c422f`,
`0x28114f63`) and the 10-byte site (`0x2813ba7c`: `4ff2614cc1f2010c6047` = `movw ip; movt ip; bx ip`).
`0x2813abdc` is stock (no hook G). Hook H and its site read back from the built file as built.

## On the unit

Headphones on; guitar in **Guitar In**. Use a scratch preset with two or three Hard Gates (one on each path too).

1. Boots, grey "GK24". Knobs on any block turn as before (this hook runs after every value change).
2. **The deciding test:** gate 1 Listen **On**. Then gate 2 Listen **On**: gate 1's Listen should turn **Off**
   by itself (check its knob) and you hear only gate 2's key.
3. Gate 1 On again: gate 2 Off. Also across paths (a gate on path 1 and one on path 2).
4. Listen stays On while you select other blocks and turn their knobs (also other knobs on the gates).
5. Turning Listen Off on a gate doesn't change the others.
6. Snapshots: switch snapshots with Listen On somewhere: as before (no freeze, no surprise changes).
7. GK22's tests still hold: copy / paste Off, save / load Off.
8. Optional: if you can assign a footswitch to a gate's Listen, does switching it On turn the other gates Off?

| Result | Means | Next |
|---|---|---|
| Only the last gate listens, the others' knobs show Off | exclusive Listen works | Clear Listen (plan step 5) |
| Others go silent but their knobs still show On | setter ran, the UI didn't refresh | trace the listener |
| Several stay On (as GK22 / GK23) | notify isn't reached or the block test doesn't match | marker build |
| Knobs stop working, or a freeze when turning a knob | hook H | GK22 |
| A gate's other knob changes when Listen goes On elsewhere | wrong parameter number | GK22 |

Risk: **medium**: hook H runs after every value change (not boot, save or load); when Listen goes On it calls
HelixCore's item writer, getter, setter and notify from inside a notify. Tested in the interpreter, not on hardware.
Worst likely: a freeze or reboot when Listen is switched On, or knob changes fail. Recovery: **GK22**, footswitches
6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.
