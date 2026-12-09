# Test build 23: exclusive Key Listen (hook G)

Status: **FAILED on the unit 2026-11-27** (owner: "It doesn't switch listen off on the other gates. Nothing
happens. It behaves in exactly the same way as in GK22"). No crash; knobs work; hook G never set another gate Off.
Cause (offline): the block edit screen's knob sets through `0x2814b134`, not `0x2813abdc`, so hook G was never
reached. Next: hook H on the notify call every change passes (KEY_LISTEN_EXCLUSIVE.md, "GK23 failed: why").
Built `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-listen --tag GK23` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY23_TEST_GK23.hxf`, MD5 `f91ddecdeb6bed2d629055f4a1c09755`
(log `build/build_gk23.log`). Code: `floor/excl_guard_arm.py`, test `floor/test_excl_guard.py`.
Research: [KEY_LISTEN_EXCLUSIVE.md](KEY_LISTEN_EXCLUSIVE.md).

Why: plan step 4 (KEY_LISTEN_PLAN.md): turning Key Listen On in one block turns it Off in every other block, so
listen signals never add up. Listen stays On while other blocks are selected.

## What changed from build 22 (GK22)

Only the main program (Entry 0, ARM): one more hook. Hooks A..F unchanged.

| Hook | Site | Covers | What it does |
|---|---|---|---|
| G | `0x2813abdc`, the start of HelixCore's public set-parameter call (`push.w {r4-r9, lr}; mov r7, r0; sub sp, #0x14; mov r0, r1`) | every parameter set through it: front-panel knobs, snapshot recall, the USB editor, pedal edit | runs the stock set first (a trampoline in the cave runs the 10 stock bytes and continues at `0x2813abe6`); if that succeeded and it set parameter 8 (Key Listen) of a Hard Gate Mono with 9+ values to a non-zero value: for every other block number 0..39 that is a Hard Gate Mono with 9+ values (tested with hook B's block copy `0x281384b0`), the stock set with the same parameter reference and the value Off |

10 bytes rewritten at the site (stock bytes checked; nothing branches into them; all seven references call the
start), 224 bytes of new code after hook F in the seg0 cave. The Off sets go through the unit's own call, so the
screen and the DSP follow, as if you had turned those knobs. Gates already Off don't change.

Not covered: Listen switched by a footswitch / controller assignment (doesn't use this call; the planned assignments
guard). Assumed, not proven: Key Listen is parameter number 8 (it is value index 8 in the stored block, proven by
GK20..GK22). If that is wrong, nothing happens (Listen just doesn't become exclusive).

Checks: the Thumb interpreter runs hook G from the patched site through the cave and the trampoline to a stub of
the rest of the set call, which runs the call's real epilogue from the stack, and a stub of `0x281384b0` over
made-up blocks 0..39 (`test_excl_guard.py`, 38 cases): parameters other than 8, path input / output references
(A = -2 / -3), Off values, failed sets and non-gate blocks set nothing else; Listen On (int, float) on a gate sets
Off on exactly the other Hard Gate Mono blocks with 9+ values (not the stock 5-value gate, other preset ids or
non-processing items), each with the caller's parameter reference and the value's type byte; the caller's result
comes back; r4..r11 and sp restored; the copy gets an 8-byte-aligned stack. Mutation check: a wrong parameter
number, block count, resume address, copy address, item size, preset id, value count, item type or prologue fails
it. The shared interpreter gained bl / bx / sp-relative loads and stores / LT, GE;
GK15..GK22 tests still pass (save 42, load 54, flow 27, clip 66, probes 32). Every build check passes (KernelCheck,
phones-menu, bus-peek, key-listen simulator, ALL OK, guard / IR-title tests; model_blob 861 of 862 as known).

Offline vs GK22: only Entry 0 differs. By address: seg0 only grows (+224 B, hook G at `0x1001f460` after hook F;
hooks D, E, F keep their addresses and bytes); the main program differs only in the tag digit (`0x280c422f`,
`0x28114f63`) and the 10-byte site (`0x2813abdc`: `4ff2614cc1f2010c6047` = `movw ip; movt ip; bx ip`). Hooks D..G
and all sites read back from the built file as built.

## On the unit

Headphones on; guitar in **Guitar In**. Use a scratch preset with two or three Hard Gates (one on each path too).

1. Boots, grey "GK23". Knobs on any block turn as before (this hook sits on every knob change).
2. **The deciding test:** gate 1 Listen **On**. Then gate 2 Listen **On**: gate 1's Listen should turn **Off**
   by itself (check its knob) and you hear only gate 2's key.
3. Gate 1 On again: gate 2 Off. Also across paths (a gate on path 1 and one on path 2).
4. Listen stays On while you select other blocks and turn their knobs (also other knobs on the gates).
5. Turning Listen Off on a gate doesn't change the others.
6. Snapshots: switch snapshots with Listen On somewhere: as before (no freeze, no surprise changes).
7. GK22's tests still hold: copy / paste Off, save / load Off.

| Result | Means | Next |
|---|---|---|
| Only the last gate listens, the others' knobs show Off | exclusive Listen works | Clear Listen (plan step 5) |
| Several stay On | parameter number or block test doesn't match | trace / marker build |
| Knobs stop working, or a freeze when turning a knob | hook G | GK22 |
| A gate's other knob changes when Listen goes On elsewhere | wrong parameter number | GK22 |

Risk: **medium**: hook G sits on every parameter change (not boot, save or load). Tested in the interpreter, not
on hardware. Worst likely: knob changes fail or the unit freezes when a knob is turned. Recovery: **GK22**,
footswitches 6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.
