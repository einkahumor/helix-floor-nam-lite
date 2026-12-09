# Test build 15: Key Listen save guard (presets, user defaults, Favorites)

Status: **PARTLY PASSED on the unit 2026-11-24.** Owner: every step passes except step 2: a preset saved with
Listen On loads with Listen On. User defaults and Favorites saved with Listen On load with Listen Off (hook B works).
Step 8: the listen signals of several blocks add together.

Analysis (2026-11-24): the front-panel save does reach hook A (save -> `0x28104670` -> `0x281071ac` -> `0x28106af4`
-> serializer `0x280fdc74` / `0x280fdb94` -> `0x28101560` -> `0x28100940` (tbb on the item's type byte) -> body packer
with r5 = item + 5, the same item layout as hook B's buffer). The block packer writes a second value array (key 12,
body + 0x94), but it is empty (n = 0) in all 2,106 factory blocks, so it is not where Listen lives. Open: does the
stored file hold On (hook A not zeroing) or Off (the reload restores On from somewhere else, e.g. a RAM copy)?
Diagnostic asked of the owner: save with Listen On, power off and on, load the preset. **Result: still On
after the power cycle**, so the stored preset holds On.

Further checks (2026-11-24), all consistent with hook A zeroing, so the contradiction is not found yet:
every save funnels into `0x28106af4` -> serializer (front panel `0x28104618` / `0x28104670` -> `0x281071ac`;
also `0x28106d8c`); the item-type table at `0x281009fc` sends type 6 to `0x28100a6a` -> `0x280fff68`; the values
packer reads value i at body + 0x0d + 5 i (type byte, then 4 bytes: converter `0x281439b4`); snapshots (key 10)
only hold controller-assigned values and per-block bypass, so they are not the source unless Key Listen is assigned.
Next: a load guard (unpacker `0x28100064`, key 11) as GK16: it is wanted as a backstop anyway, and it tells
whether the On comes from the block's stored values (reload Off) or from somewhere else (still On). `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --tag GK15` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY15_TEST_GK15.hxf`,
MD5 `8e0e8021debba2c6d6ab7d643d6b29cf` (log `build/build_gk15.log`). Code: `floor/save_guard_arm.py`, test `floor/test_save_guard.py`.
Research: [KEY_LISTEN_SAVE_GUARD.md](KEY_LISTEN_SAVE_GUARD.md).

## What changed from build 14 (GK14)

Only the main program (Entry 0, ARM): two hooks sharing one check (124 bytes in the seg0 cave; 10 bytes
rewritten at each of two call sites, stock bytes checked, nothing branches into them).

| Hook | Site | Covers | What it does |
|---|---|---|---|
| A | `0x280fffee` (block-body packer, before the knob values) | every preset write: front-panel save, HX Edit save, storage | in the copy being packed: a Hard Gate Mono (preset id 122) with 9+ values gets value 8 (Key Listen) = 0 |
| B | `0x28138500` (block copy `0x281384b0`) | Save as user default, Favorites (front panel and HX Edit) | the same on the 0x122-byte block copy, processing blocks (type 6) only |

Only copies change: the live sound is never touched by a save. Saving with Listen On keeps listening;
the stored preset / default / Favorite has Listen Off. Side effect: HX Edit reading the edit buffer gets
Off (it doesn't show the knob anyway); anything that copies a block (copy / paste) gives Listen Off.

**Not covered yet:** Key Listen assigned to a snapshot, footswitch or pedal (stored apart from the block).
Don't assign it. Presets saved by GK14 with Listen On still load On (no load guard): re-save them.

Offline vs GK14: only Entry 0 differs (Entry 1 stays stock); seg0 +124 B (cave `0x1001f2a8`, hook A `0x1001f2a8`, B `0x1001f2e0`, 3,292 B of cave left); the only other changed bytes are the two 10-byte sites and the tag digit (`0x280c422f`, `0x28114f63`). The interpreter test also passes on the bytes read back from the built file.

Checks: the Thumb interpreter runs both hooks from the patched sites through the caves to stubs (30 cases:
Listen On int / float, Off, stock 5-value gate, other preset ids, other item types, results kept; nothing
else in memory changes; r4..r11, sp, lr as stock); mutation check: a wrong preset id, value offset, type or
count fails the test. Plus every build check (KernelCheck, phones-menu, bus-peek, key-listen simulator,
l6ia_verify, guard and IR-title tests).

## Before installing

**Back up the presets with HX Edit** (File > Backup), then quit HX Edit. This build changes code that runs
while a preset is written to storage; a fault there could leave that one preset damaged.
Test on a scratch preset slot, not a gig preset.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK15". A Hard Gate with Listen works as in GK14 (Listen On: the phones carry the key).
2. **Preset save**: scratch preset, Hard Gate, Key Listen **On**, change Open too. Save. Listen keeps playing
   in the phones (save doesn't change the sound). Load another preset, come back: Key Listen **Off**,
   the new Open value kept.
3. Same with a second gate on path 2 and other blocks edited: every other knob as saved.
4. **HX Edit save** (if you use it): Listen On on the unit, save from HX Edit, reload: Off. Quit HX Edit after.
5. **User default**: Listen On, save the block's settings as the user default; add a new Hard Gate: Listen **Off**,
   the other saved defaults kept. (Reset the default afterwards if you like.)
6. **Favorite**: Listen On, save the block as a Favorite; insert it: Listen **Off**, other knobs as saved.
7. Saving with Listen Off still works and stores Off; a preset with no Hard Gate saves and loads as before.
8. Side question: gate A High Cut low (dull), gate B Low Cut high (thin), both Listen On: dull only (one block
   routed) or dull + thin together (the keys add)? Then A's Listen Off: B's thin sound alone, for comparison.
   **Result 2026-11-24 (owner): multiple block listen signals get added together**, as designed; GK14's
   "only the first is heard" was two identical keys summing.

| Result | Means | Next |
|---|---|---|
| Boot fails / hangs | an Entry 0 change is refused | GK14 (or GK11); split hook A vs B |
| Freeze while saving | hook A | reinstall GK14, restore the backup; build hook B only |
| Freeze on Save as default / Favorite | hook B | reinstall GK14; build hook A only |
| Saved preset loads with Listen On | hook A not on this save path | trace that path |
| Default / Favorite keeps Listen On | hook B not on that path | trace it |
| Other knobs lost after save | wrong offset | GK14; check the body layout |
| All as listed | save guard (A + B) passed | next: assignments (snapshots / controllers), load guard |

Risk: **medium**: new code on the save paths of presets, defaults and Favorites (only bytes of a copy change;
tested in the interpreter, not on hardware). Worst likely: a freeze while saving (one preset damaged:
restore from the backup). Audio, DSP and boot paths are untouched. Recovery: **GK14** (or GK11),
footswitches 6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.
