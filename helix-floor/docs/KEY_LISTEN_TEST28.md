# Test build 28: Clear Listen fix (param A = -2)

Status: **not flashed on its own; its fix PASSED on the unit 2026-11-29 inside GK29** ([KEY_LISTEN_TEST29.md](KEY_LISTEN_TEST29.md)). Built 2026-11-29: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --clear-listen --tag GK28` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY27_TEST_GK28.hxf`,
MD5 `c5562654347242eb3fa3faf61170fa6b` (log `build/build_gk28.log`). Code: `floor/clear_listen_arm.py`, test
`floor/test_clear_listen.py`. Previous: [KEY_LISTEN_TEST27.md](KEY_LISTEN_TEST27.md).

Why: GK27 on the unit (2026-11-29): Clear Listen is in the right place and shows "Key Listen Off", but a Hard Gate
with Listen On stays On.

Cause: hook J read and set Listen with param A = -3. The getter (`0x2813ee40`) and setter (`0x2813f3f4`) take
A = -3 on a block as "its second model" (r2 = 1); a Hard Gate has one model, so the read failed and the block was
skipped. The stock panel's own getter call (`0x280ad9f4`) uses **A = -2** for a normal block (-3 only for a path's
position 10). The research note had the two the wrong way round, and the test pinned the wrong value.

## What changed from build 27 (GK27)

Only hook J's Clear Listen loop (Entry 0, ARM):

- Param A = -2 (`0xfffffffe`) for the read and the set.
- Each path's positions 10 and 19 (the path ends: User Default refuses them, the public wrappers special-case
  A = -2 there) are skipped, never read or set.

Hook I (the "Clear / Listen" text), the two site patches and items 0..7 are byte-for-byte as in GK27.

## Checks (offline)

- Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, every guard
  test, Listen table, assignments guard 70 cases, Clear Listen 23 cases).
- `test_clear_listen.py` now pins A = -2 itself (not from the module) and puts gate-looking blocks with Listen On at
  10, 19, 30 and 39: they are never copied, read or set. Mutation check: A = -3, skipping only 10, only 19, or a
  path length of 21 each make the test fail.
- Offline diff against GK27: only Entry 0 differs. In the main program: the tag digit (`0x280c422f`, `0x28114f63`) and
  hook J's code from `0x1001f6de` (seg0 + 16 bytes, 492 B for I + J). Nothing below the cave and no site byte
  changes; 2,044 bytes of cave left. Model blobs as before (861 of 862 round-trip; blob 2 and 863 as known).

## On the unit

Headphones on; guitar in **Guitar In**. Scratch preset with two Hard Gates (and some other blocks).

1. Boots, grey "GK28". Knobs on any block turn as before.
2. **The GK27 failure:** gate 1 Listen On with the knob (you hear the key). Select any *other* block, ACTION, page 2,
   slot 3 (Clear / Listen). "Key Listen Off", the panel closes; gate 1 shows Listen **Off** and the phones are back
   to normal.
3. Same from gate 1 itself (ACTION on the listening gate): Off.
4. A gate on path 2 (and, if you like, one on the B lane of a split): Listen On, Clear Listen: Off.
5. Clear Listen with nothing listening: the message, nothing changes.
6. Quick regression: page 1 and page 2 slots 1..2 as before; exclusive Listen (gate 2 On turns gate 1 Off); save
   with Listen On and reload: Off.

| Result | Means | Next |
|---|---|---|
| 2..6 as described | Clear Listen works | the eraser picture (owner's request), then Listen graphics |
| 2 Off, 4 stays On | blocks on path 2 / B lane are numbered differently | GK28 is still safe to keep; report which position |
| 2 still On | the set doesn't reach it either | GK26 / GK27; report |
| Freeze or reboot on the press | hook J | GK26 |

Risk: **low to medium**, the same as GK27: one UI hook path changed (the loop's param A and two skipped positions).
Recovery: **GK26** (or GK27; footswitches 6 + 12 at power-on if needed). Before installing other firmware:
Headphones Monitor back to 1..3.
