# Test build 22: Key Listen clipboard guard (hook F)

Status: **PASSED on the unit 2026-11-27.** Owner: all steps pass: a block copied with Listen On pastes with Listen
Off (same and other preset), the original stays On, other knobs right. Moving a block with Listen On keeps Listen On
(moves don't use the clipboard). GK21's save / load tests still hold.

Built 2026-11-26. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --tag GK22` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY22_TEST_GK22.hxf`, MD5 `f7b8fe1b6179e7bc5817bd9c8f4b24d4`
(log `build/build_gk22.log`). Code: `floor/clip_guard_arm.py`, test `floor/test_clip_guard.py`.

Why: GK21 on the unit (2026-11-26): a block copied with Listen On is pasted with Listen On. Owner: a block must never
be pasted with Listen On.

## Trace (offline, 2026-11-26)

HelixCore keeps one block clipboard: a 0x122-byte grid item (type byte, u32 id, body at +5) at `core + 0x50ec`.

- Filled only by `0x281394ac` and `0x28139548`, both with the item writer `0x2813f9ec` (the one hook B's block copy
  and the flow buffers use). Callers: the front-panel handler `0x280afffc`; `0x28139548` also from the remote
  handler `0x280f32fc` (command `0x53`; `0x54` pastes).
- Pasted by `0x281395e0`, `0x281396fc`, `0x28139800` (all through `0x281411f4`); cleared by `0x281398dc`; copied out
  by `0x28139944`. Nothing else uses `core + 0x50ec`.

## What changed from build 21 (GK21)

Only the main program (Entry 0, ARM): one more hook. Hooks A..E unchanged.

| Hook | Sites | Covers | What it does |
|---|---|---|---|
| F | `0x28139514` and `0x281395ae` (both `mov r5, r0; mov r0, r4; bl 0x2813e654; mov r0, r5`, right after the clipboard is filled) | every copy into the block clipboard, so every paste | while HelixCore is still locked: if the clipboard holds a processing block (type 6) that is a Hard Gate Mono (preset id 122) with 9+ values, value 8 (Key Listen) = 0; then the stock unlock |

10 bytes rewritten at each site (stock bytes checked; nothing branches into them), 76 bytes of new code (one cave
for both sites) after hooks D / E in the seg0 cave. Only the clipboard changes: the block you copy from keeps Listen
On; every paste of it is Off.

Possible: if the unit also uses the clipboard for other edits (moving a block, for example), the moved block could
come out with Listen Off (the safe direction). Note when it happens.

Checks: the Thumb interpreter runs hook F from both sites through the cave to a stub of the unlock `0x2813e654`
(`test_clip_guard.py`, 66 cases: gates with Listen On int / float, Off, 12 values, the stock 5-value gate, other
preset ids, non-processing item types, three writer results, each at both sites). Listen is zeroed before the
unlock in exactly the matching gates, nothing else in or around the clipboard changes, the unlock gets the handle,
r0 / r5 = the writer's result as stock, r4 / r6..r11 / sp restored. Mutation check: a wrong clipboard offset,
unlock address, preset id, value offset, value count or item type fails it. GK15..GK21 tests still pass (save 42, load 54, flow 27). Every build check passes (KernelCheck,
phones-menu, bus-peek, key-listen simulator, ALL OK, guard / IR-title tests; model_blob 861 of 862 as known).

Offline vs GK21: only Entry 0 differs. By address: seg0 only grows (+76 B, hook F at `0x1001f414` after hooks D / E,
which keep their addresses and bytes); the main program differs only in the tag digit (`0x280c422f`, `0x28114f63`)
and the two 10-byte sites (`4ff2154cc1f2010ce047` = `movw ip; movt ip; blx ip`). Hooks D, E, F and all sites read
back from the built file as built.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK22". Listen works as before.
2. **The deciding test:** Hard Gate with Listen On; **copy** it; **paste** it into an empty slot. The pasted block:
   Listen **Off**? The original: still **On**? Key, Low Cut, High Cut on the pasted block as on the original?
3. Paste it into another preset too: Off?
4. Copy a Hard Gate with Listen Off, and some other block; paste: as before.
5. Move a block with Listen On (drag / move, not copy): does it stay On? (Either is fine; just note which.)
6. GK21's tests still hold: save with Listen On, reload: Off; presets load and play as before.

| Result | Means | Next |
|---|---|---|
| Pasted Off, original On, other knobs right | copy / paste can't spread Listen On | the planned features (exclusive Listen first) |
| Pasted still On | the paste doesn't come from this clipboard | trace further |
| Moving a block turns Listen Off | moves go through the clipboard | decide if acceptable |
| Other knobs wrong on the pasted block | wrong offset | GK21 |
| Freeze on copy | hook F | GK21 |

Risk: **low to medium**: new code only on block copy (not on boot, save or load); only Hard Gate Mono's value 8 in
the clipboard can change. Tested in the interpreter, not on hardware. Worst likely: a freeze when copying.
Recovery: **GK21**, footswitches 6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor
back to 1..3.
