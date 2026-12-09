# Test build 16: Key Listen load guard

Status: **PARTLY PASSED on the unit 2026-11-24 (no crash; the guard does not stop presets).** Owner: the GK15
scratch preset loaded with Listen Off, but the owner is not sure it had really been saved with Listen On. A preset
newly saved with Listen On still loads with Listen On, also after a reboot. User defaults and Favorites load Off.
Switching snapshots, moving around and opening menus change nothing (no internal-unpack side effect).
So hook C (and hook A) do nothing for presets on this unit: either the preset load / save does not pass these
sites, or it passes them with a body the check does not match. Next: a marker build (GK17) to tell which.

Built 2026-11-24. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --tag GK16` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY16_TEST_GK16.hxf`,
MD5 `b290181f490616d2b2136c5a2b5ffa5c` (log `build/build_gk16.log`). Code: `floor/load_guard_arm.py`, test `floor/test_load_guard.py`.

Why: GK15 ([KEY_LISTEN_TEST15.md](KEY_LISTEN_TEST15.md)) partly passed. Its preset-save hook (A) did not keep
Key Listen out of stored presets (still On after a power cycle) and the cause is not found. A load guard is
wanted as a backstop anyway, and its result tells where the stored On lives.

## What changed from build 15 (GK15)

Only the main program (Entry 0, ARM): one more hook, using GK15's check.

| Hook | Site | Covers | What it does |
|---|---|---|---|
| C | `0x28101220` (grid-entry unpacker, the call to the block-body unpacker `0x28100064` for processing blocks) | every block read from a preset: loading from storage, HX Edit sending a preset, anything else that unpacks a signal flow | after the body is read: a Hard Gate Mono (preset id 122) with 9+ values gets value 8 (Key Listen) = 0 |

10 bytes rewritten at the site (stock bytes checked; nothing branches into it), the new code in the seg0 cave.
GK15's hooks A and B stay as they were.

Offline vs GK15: only Entry 0 differs (Entry 1 stays stock); seg0 +64 B (hook C at `0x1001f324`, after GK15's
save guard, which keeps its address `0x1001f2a8`); the only other changed bytes are the 10-byte site and the tag
digit (`0x280c422f`, `0x28114f63`). Hooks A, B and C read back from the built file as built.

Possible side effect: if the unit unpacks a signal flow internally while you edit (not only when loading), Listen
could turn Off on its own at that moment (the safe direction). Note when it happens if you see it.

Checks: the Thumb interpreter runs hook C from the patched site through the cave to a stub of the unpacker
(27 cases: Listen On int / float, Off, stock 5-value gate, other preset ids, results kept; nothing else changes;
r0..r3, sp, lr reach the unpacker as stock; r4..r11, sp restored); mutation check: a wrong preset id, value offset,
count or unpacker address fails it. GK15's save-guard test still passes. Plus every build check.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK16". Listen works as in GK15.
2. **The deciding test**: load the scratch preset that GK15 stored with Listen On. Key Listen shows **Off**?
3. Turn Listen On, save, load another preset, come back: **Off**. Power off and on, load it: **Off**.
4. Listen On, then just move around: select other blocks, switch paths, open and close menus, change snapshots.
   Listen should stay On until you change preset (step 3). Note anything that turns it Off by itself.
5. User default and Favorite with Listen On: still Off when used (as GK15).
6. A preset with no Hard Gate and a preset with a gate at Listen Off load and play as before.

| Result | Means | Next |
|---|---|---|
| Boot fails / hangs | the new hook is refused | GK15 (or GK11) |
| Freeze while loading a preset | hook C | GK15; check the hook |
| Step 2 / 3 Off | the stored On is in the block's own values; hook A misses it on save | load guard works; keep tracing hook A |
| Step 2 / 3 still On | the On comes from somewhere else (not the block's values) | trace where (snapshots, controllers, another copy) |
| Listen turns Off by itself in step 4 | the unit unpacks internally | note what triggered it; decide if it's acceptable |
| Other knobs wrong after load | wrong offset | GK15 |

Risk: **medium**: new code on every preset load (only Hard Gate Mono's value 8 can change; tested in the
interpreter, not on hardware). Worst likely: a freeze on preset load or at boot (the unit loads the last preset
when it starts): recovery is then the update mode. Audio and DSP are untouched. Recovery: **GK15** (or GK11),
footswitches 6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.
