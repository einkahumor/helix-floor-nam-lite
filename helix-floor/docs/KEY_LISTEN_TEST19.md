# Test build 19: save marker on hook A (diagnostic)

Status: **ran on the unit 2026-11-25: marker never fired.** Owner: preset with Key Self, Listen On, saved; after a
reload Key stayed **Self** and Listen was still **On**. So preset save never packs the Hard Gate through hook A
(0x280fffee in the block packer 0x280fff68): the stored preset is written another way. Together with GK17
(load never unpacks it through hook C), the msgpack signal-flow pack / unpack chain is not the preset storage
path. Next: find the real preset save / load path.

Built 2026-11-25. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --save-mark --tag GK19` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY19_TEST_GK19.hxf`, MD5 `98b1aace99dfb9aa084a82376215819d`
(log `build/build_gk19.log`). Code: `floor/save_guard_arm.py` (`mark_key`, `mark=True`), test `floor/test_save_guard.py`.

A diagnostic build, not a feature: not meant to stay installed.

Why: GK18's probe line can't show anything (the Global Settings line is formatted once at boot,
[KEY_LISTEN_TEST18.md](KEY_LISTEN_TEST18.md)), and HX Edit's export drops the added gate knobs. GK17 showed preset
load never passes hook C with the gate. Still open: does preset save pass hook A with the gate? GK15 / GK16's
hook A zeroes Listen in what it packs, yet a saved preset reloads On.

## What changed from build 16 (GK16)

Only hook A's code in the seg0 cave (save guard 124 -> 176 bytes; hook C's piece moves up behind it). Before GK16's
Listen check, hook A also sets **Key = DI** (value index 5, int 1, shown "Guitar") in every Hard Gate Mono body
(preset id 122) with 6 or more values that it packs. The same marker code as GK17's (now shared:
`save_guard_arm.mark_key`; GK17's hook C code is byte for byte unchanged). Hooks B and C unchanged; GK17's load
marker is not in this build.

Side effect (intended): **every preset saved on this build that has a Hard Gate Mono stores Key = Guitar** if hook A
reaches it. Use a scratch preset only; don't save real presets on GK19 (or reset their Key afterwards).

Checks: the Thumb interpreter runs hook A with the marker (`test_save_guard.py`, now 42 cases: GK15's 30 plus 9
marker cases on hook A (6-value, 5-value, 9-value gates, Listen On / Off, int / float, other preset ids) and 3 on
hook B, which stays as before). Only Key (and Listen at 9+ values) changes. A wrong Key position, DI value, value
type, 6-value minimum or preset id fails it. GK17's hook C code builds byte for byte as before; load guard 54 and
probe 32 cases still pass. Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator,
ALL OK, guard / IR-title tests; model_blob 861 of 862 as known).

Offline vs GK16: only Entry 0 differs. By address: seg0 differs only in the cave (`0x1001f2b0..`, seg0 +52 B: hook A
grew, hook B and C's pieces moved up); the main program only in the tag digit (`0x280c422f`, `0x28114f63`) and
the address bytes of sites C (`0x28101222`) and B (`0x28138502`), which point at the moved pieces. Site A unchanged.
All three hooks and sites read back from the built file as built.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK19".
2. Scratch preset with a Hard Gate: **Key = Self**, **Listen On**. **Save**. Right after saving, before anything
   else: Key and Listen?
3. Load another preset, come back: Key? Listen?
4. Power off and on, load it: Key? Listen?

| Step 3 / 4 result | Means | Next |
|---|---|---|
| Key Guitar, Listen Off | hook A packs the stored gate and its zeroing works (then GK16 should have stored Off: recheck) | compare with GK16 |
| Key Guitar, Listen On | hook A packs the stored gate, but Listen comes back On from somewhere else (not value 8 of that body) | find where the stored On lives |
| Key Self, Listen On | preset save doesn't pack the gate through hook A | find the real save path |
| Key turns Guitar already in step 2 | hook A changes the live block, not a copy | note it; the save guard would then also turn Listen Off live |
| Boot fails / freeze on save | the new code | GK16 |

Risk: **medium-low**: the same site and call as GK15 / GK16 (ran fine on the unit), 52 more bytes of the same marker
code GK17 ran on hook C; only Hard Gate Mono's Key and Listen values in what is saved can change. Recovery: **GK16**
(or GK17), footswitches 6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.

## Trace after GK19 (offline, 2026-11-25): how a preset is really stored

Front-panel Save (`0x280cf02c` / `0x280cf798`, by the "Save Preset" strings) -> `0x28104670` -> `0x281071ac`, which
runs **two** save functions, one after the other (the second only if the first succeeded):

1. `0x28106af4` -> `0x280fdc74` / `0x280fdb94`: HelixCore fills the flow buffer `0x281dd46c` (`0x28137fd8`), then it
   is packed as msgpack item by item (`0x28101560`: 20 items at +1, stride 0x122 -> `0x28100940` -> type 6 ->
   `0x280fff68`, hook A). The static path to hook A is sound (the dispatcher passes item + 5, as hook A expects).
2. `0x28106c54` -> `0x280fc398` / `0x280fc29c` (`presetSerializer.c`): writes **raw memory images**: key 9 = the
   0x16a9-byte buffer `0x281f7060` as a msgpack str16 (`da 16 a9`), key 8 = the flow buffer `0x281dd46c` refilled
   by `0x28137fd8`, also raw. No block packer is involved: hooks A and C can never see these.

0x16a9 = 1 + 20 x 0x122: the flow buffer is 20 grid items (type byte, id, body at +5), the same layout hook B
sees. Every flow buffer is filled by `0x28137fd8` -> `0x281401d8` (its only caller, the `bl` at `0x28138016`) ->
`0x2813f9ec` (the recursive item writer; hook B's `0x2814019c` is another caller of it). `0x281f7060` is filled the
same way, by `0x280fbea0` (`0x28137fd8` at `0x280fbf86`), at the start of save 1.

Fits GK15..GK19: the stored preset loads from the raw images (2), so a marker or a zeroed Listen in (1)'s msgpack
never comes back, and load never unpacks blocks through hook C. Hook B works because it sits on the same item
writer for single-block copies.

Proposed guard (hook D): at `0x28138016`, after `0x281401d8` fills the buffer (r7 = buffer, callee-saved), check the
20 items at buffer + 1 + k x 0x122: item type 6, Hard Gate Mono, 9+ values -> Listen (value 8) = 0, with hook B's
check. Covers both raw images and the msgpack copy (all are filled here). Side effects: only copies are changed;
callers of `0x28137fd8` are the serializers and the load-path snapshot, so (as with user defaults) Listen alone
won't count as a change to the preset. Load side for later: `0x28137dc0` (loads the stored image into HelixCore).
(Corrected 2026-11-25: `0x28137dc0` is not the load; the load is `0x28137f30`, see [KEY_LISTEN_TEST21.md](KEY_LISTEN_TEST21.md).)
