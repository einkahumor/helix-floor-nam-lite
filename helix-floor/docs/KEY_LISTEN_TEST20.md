# Test build 20: Key Listen flow guard (hook D)

Status: **PASSED on the unit 2026-11-25.** Owner: a preset saved with Listen On loads with Listen **Off**, also
after a reboot and with gates on both paths. Moving blocks, copying, switching paths and making parallel paths don't
turn Listen On or Off by themselves (one early impression of a change couldn't be reproduced; probably a user
error). Other presets work as expected. Not yet covered (as planned): presets saved On on earlier builds.

Built 2026-11-25. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --tag GK20` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY20_TEST_GK20.hxf`, MD5 `ce2d78056059301aff61a0e52b1186d0`
(log `build/build_gk20.log`). Code: `floor/flow_guard_arm.py`, test `floor/test_flow_guard.py`.

Why: the trace after GK19 ([KEY_LISTEN_TEST19.md](KEY_LISTEN_TEST19.md)) found that a preset save writes HelixCore's
flow buffers into the file as raw images (presetSerializer, 0x16a9 bytes = 1 + 20 blocks x 0x122). Hooks A and C
sit on a msgpack pack / unpack the stored preset never uses for loading. Every flow buffer is filled in one place:
HelixCore's `0x28137fd8` calls the whole-flow writer `0x281401d8` from `0x28138016` only.

## What changed from build 16 (GK16)

Only the main program (Entry 0, ARM): one more hook. GK16's hooks A, B and C stay as they were (no markers).

| Hook | Site | Covers | What it does |
|---|---|---|---|
| D | `0x28138010` (`mov r2, r7; mov r1, r8; mov r0, r6; bl 0x281401d8`) | every whole-flow buffer HelixCore fills: both raw images a preset save writes, the msgpack copy, the load-path snapshot | after the buffer is filled: in each of the 20 blocks of type 6 that is a Hard Gate Mono (preset id 122) with 9+ values, value 8 (Key Listen) = 0 |

10 bytes rewritten at the site (stock bytes checked; nothing branches into it), 88 bytes of new code in the seg0
cave. Only the filled copy changes, never the live blocks: Listen stays On while you play until you change preset.

Expected side effect: Listen alone no longer counts as a change to the preset, as with user defaults since GK15.
Possible: if the unit also uses these buffers to rebuild the live preset somewhere (undo, moving blocks, path
changes), Listen could turn Off at that moment (the safe direction). Note when it happens if you see it.

Not yet covered: presets saved earlier with Listen On (GK14..GK19) still load On. The load side (`0x28137dc0`, the
stored image into HelixCore) comes later.

Checks: the Thumb interpreter runs hook D from the patched site through the cave to a stub of `0x281401d8` that
fills a made-up 0x16a9-byte buffer (`test_flow_guard.py`, 27 cases: gates with Listen On int / float, Off, the stock
5-value gate, other preset ids, non-processing item types, gates in the first, last and every slot, empty flows,
three writer results). Only value 8 of the matching gates changes, nothing else in or around the buffer; r0..r2 and
lr reach the writer as stock; r0 comes back; r4..r11 and sp are restored. Mutation check: a wrong item size,
buffer length, writer address, preset id, item type, value offset or value count fails it. GK15 / GK16 tests
(save 42, load 54, probes 32) still pass and those hooks build byte for byte as in GK16. Every build check passes
(KernelCheck, phones-menu, bus-peek, key-listen simulator, ALL OK, guard / IR-title tests; model_blob 861 of 862
as known).

Offline vs GK16: only Entry 0 differs. By address: seg0 only grows (+88 B, hook D at `0x1001f364`, after GK16's
pieces, which keep their addresses); the main program differs only in the tag digits (`0x280c422e..f`,
`0x28114f62..3`) and the 10-byte site (`0x28138010`: `4ff26530c1f201008047` = `movw r0; movt r0; blx r0`).
Hooks A..D and all four sites read back from the built file as built.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK20". Listen works as before.
2. **The deciding test:** scratch preset with a Hard Gate, **Listen On**, Key and Low / High Cut anything. **Save**.
   Listen should still be **On** right after saving.
3. Load another preset, come back: Listen **Off**? Key, Low Cut, High Cut and the other knobs as saved?
4. Power off and on, load it: Listen **Off**?
5. Listen On, then move around: select other blocks, move a block, switch paths, open menus, change snapshots, undo
   if you use it. Note anything that turns Listen Off by itself.
6. A preset with no Hard Gate, one with Listen Off, and an older preset saved On (still On: expected) load and play
   as before.

| Result | Means | Next |
|---|---|---|
| Step 3 / 4 Off, other knobs right | the guard works: presets can't be stored with Listen On | load side; then the planned features |
| Step 3 / 4 still On | the loaded image is not filled here | trace `0x281f7060` (key 9) and the load side |
| Listen Off right after saving (step 2) | the save also rebuilds the live preset from the buffer | decide if acceptable |
| Other knobs wrong after load | wrong offset | GK16 |
| Freeze on save / at boot | hook D | GK16 |

Risk: **medium**: new code on every flow-buffer fill (every preset save, and some other moments); only Hard Gate
Mono's value 8 in the copy can change. Tested in the interpreter, not on hardware. Worst likely: a freeze on save
(recovery then the update mode). Audio and DSP untouched. Recovery: **GK16** (or GK11), footswitches 6 + 12 at
power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.
