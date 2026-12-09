# Test build 25: one Listen-model table for every guard (refactor)

Status: **PASSED on the unit 2026-11-28** (steps 1..6 as GK24). Step 7: "Snapshots can change key listen": a
snapshot recall can turn Listen On. Not caused by this build: no hook touches snapshot recall, and this is the gap
KEY_LISTEN_SAVE_GUARD.md already names (snapshot values and controller min / max are stored apart from the block
body; snapshot recall sets through the public set call). Closed by the planned **assignments guard**. GK25 is the
new reference / recovery build.

Built 2026-11-28: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--tag GK25` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY25_TEST_GK25.hxf`, MD5
`8daf328c1a7bb55248be6e110f6bd182` (log `build/build_gk25.log`). Code: `floor/listen_table_arm.py`, test
`floor/test_listen_table.py`. Design: [KEY_LISTEN_CLEAR.md](KEY_LISTEN_CLEAR.md) ("All dynamics blocks").

Why: Key / sidechain is planned for every dynamics block, mono and stereo, except the Legacy blocks. Every Listen
guard has to cover all of them. Up to GK24 each hook hard-coded Hard Gate Mono (preset id 122, Listen = value 8).
Listen's value index differs per model, and the seg0 cave has about 2.6 KB left, so copying a check per model into
every hook doesn't scale. **This build should behave exactly like GK24 on the unit**; it only changes how the hooks
recognise a Listen block.

## What changed from build 24 (GK24)

Only the main program (Entry 0, ARM).

- New: the **model table** (80 bytes in the seg0 cave, at `0x1001f2a8`), one row per model with Key Listen:
  (preset id, Listen's value index, its byte offset). It has two routines. FIND(body) returns the matching row: the
  preset id matches and the body has more values than the index, so an old preset saved before that model had
  Listen is left alone. ZERO(body) sets that Listen to Off. Today the table has one row: Hard Gate Mono, 122, value 8.
- Hooks A, B (save, user default / Favorites), C (preset body load), D, E (stored preset images), F (clipboard):
  same sites, same behaviour. Instead of their own Hard Gate check they call ZERO. Hook A saves and restores `lr`
  around the call.
- Hook H (exclusive Listen): same site. A change counts when it sets the changed block's **own** Listen index
  (from the table) to On. Each other Listen block is set Off through a local copy of the caller's parameter
  reference, with B = **that block's** Listen index, and the value Off of **its own** Listen type. So exclusive
  Listen works across different models once they have rows.
- Adding a model later = one row in `listen_table_arm.MODELS`; no hook changes.

Without `--listen-table` every hook builds exactly as before: the old mode was checked byte for byte against GK24's
file (save 124 B, load 64, flow 176, clip 76, notify 332, all identical).

## Checks (offline)

- Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, guard
  and IR-title tests).
- `test_listen_table.py`, in the Thumb interpreter:
  - FIND / ZERO on their own, with made-up tables of 1 to 5 models, 12 preset ids and 0..23 values: 1,740 cases.
    Only the right 4 bytes are zeroed; registers and memory are otherwise kept.
  - Every earlier guard test runs again with the hooks in table mode: save 42, load 54, flow 27, clip 66, notify 74.
    All pass with the same expectations.
  - Hook H with three models (ids 122 / 300 / 7, Listen at 8 / 12 / 3, one float-typed Listen). On in any block
    turns every other Listen block Off, each with its own index and its own type. A model that isn't in the table,
    and a block with too few values, are never touched. A parameter that is Listen in another model but not in
    this one does nothing.
  - MODELS agrees with save_guard_arm and with stage_key_listen's slot.
- Mutation check: a table row with a wrong index (7, 9) or a wrong id (123) makes the guard tests fail; an extra
  row for another model doesn't.
- Offline diff against GK24: only Entry 0 differs. In the main program, only the tag digit (`0x280c422f`,
  `0x28114f63`) and the new cave addresses in the 8 hook sites (`0x280fffee`, `0x28101220`, `0x28137f68`,
  `0x28138010`, `0x28138500`, `0x28139514`, `0x281395ae`, `0x2813ba7c`: `movw` / `movt` immediates) differ. seg0
  below the table is unchanged. The cave shrank by 48 bytes (2,692 bytes left, GK24: 2,644).

## On the unit

Same as GK20..GK24; nothing new should be visible. Headphones on; guitar in **Guitar In**. Use a scratch preset with
two or three Hard Gates (one on each path).

1. Boots, grey "GK25". Knobs on any block turn as before.
2. Exclusive Listen (GK24): gate 1 Listen On, then gate 2 On: gate 1 turns Off by itself, across paths too.
3. Save with Listen On, reload: Listen Off (GK20). Power cycle, reload: still Off.
4. A preset saved with Listen On on an older build (GK14) loads Off (GK21).
5. Copy a gate with Listen On, paste: the pasted gate is Off; the original keeps On (GK22).
6. Save a gate with Listen On as user default / Favorite, add it: Listen Off (GK15).
7. Snapshots, moving blocks: as before.

| Result | Means | Next |
|---|---|---|
| All as GK24 | the table works on hardware | Clear Listen (hooks I + J) on the table |
| One guard fails (Listen stays On somewhere) | that hook's call to the table | GK24; compare that hook's code |
| Freeze when saving, loading, pasting or turning Listen On | a hook's call | GK24 |

Risk: **low to medium**. It touches every proven guard hook, though the old mode is unchanged and the table mode
passes all the old tests in the interpreter. Recovery: **GK24** (footswitches 6 + 12 at power-on if needed). Before
installing other firmware: Headphones Monitor back to 1..3.
