# Test build 17: load guard marker (diagnostic)

Status: **ran on the unit 2026-11-24: marker never fired.** Owner: preset with Key Self, Listen On, saved; load
another and back: Key Self, Listen On; after a reboot: Key Self, Listen On; a new Hard Gate in an empty slot: Key Self,
Listen Off (as it should). So hook C never sees the gate when a preset loads: the preset load does not go through
the hooked unpacker site (hook B's identical check works on block copies, so a body mismatch is unlikely). The same
probably holds for hook A on save. Next: find the real preset load / save path.

Built 2026-11-24. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --load-mark --tag GK17` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY17_TEST_GK17.hxf`,
MD5 `5d65a15dae6a46be9b69ae7568405a6e` (log `build/build_gk17.log`). Code: `floor/load_guard_arm.py` (`mark=True`), test `floor/test_load_guard.py`.

A diagnostic build, not a feature: it is not meant to stay installed.

Why: GK16 ([KEY_LISTEN_TEST16.md](KEY_LISTEN_TEST16.md)) did not stop a preset saved with Listen On from loading
On. Either the preset load never passes hook C, or it passes it with a body the check doesn't match (preset id,
value count, or Listen not at value 8). The marker tells which.

## What changed from build 16 (GK16)

Only hook C's code in the seg0 cave (64 -> 116 bytes, same address `0x1001f324`, same site `0x28101220`).
After a block body is unpacked, before GK16's Listen check: a Hard Gate Mono (preset id 122) with **6 or more**
values gets **Key = DI** (value index 5, int 1; shown as "Guitar" because of `--key-label`). GK16's Listen check
(9+ values: Listen Off) follows unchanged. Hooks A and B unchanged.

Side effect (intended): every Hard Gate Mono comes up with Key = Guitar (DI) after any preset load, so gates keyed
on Self will act differently. Use a scratch preset; don't play a gig on this build.

Checks: the Thumb interpreter runs hook C in both modes (54 cases: GK16's 27 plus 27 marker cases: 6-value,
5-value, 9-value gates, Listen On / Off, int / float, other preset ids). Only the Key value (and Listen when 9+
values) changes. The test fails if Key's position, DI value, value type or the 6-value minimum is wrong.
GK15's save-guard test still passes. Plus every build check (KernelCheck, phones-menu, bus-peek, key-listen
simulator, ALL OK, guard and IR-title tests; model_blob 861 of 862 as known).

Offline vs GK16: only Entry 0 differs; by address, seg0 differs only inside hook C's cave (`0x1001f330..0x1001f363`,
seg0 +52 B), the main program only in the tag digit (`0x280c422f`, `0x28114f63`). Site C reads
`4ff22530c1f201008047` (same as GK16); hooks A and B unchanged; the cave reads back as built.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK17".
2. Scratch preset with a Hard Gate: set **Key = Self**, **Listen On**. Save. Load another preset, come back.
   Note two things: **Key** (Self or Guitar) and **Listen** (On or Off).
3. Power off and on, load the same preset: Key and Listen again.
4. Add a new Hard Gate to an empty slot (no preset load): Key should show its default, Self.

| Step 2 / 3 result | Means | Next |
|---|---|---|
| Key Guitar, Listen Off | hook C works on this load (then GK16 should have too: recheck GK16's test) | compare with GK16 |
| Key Guitar, Listen On | hook C runs on this block, but Listen isn't value 8 or the count is under 9 there | find Listen's real position on load; fix both hooks |
| Key Self, Listen On | presets don't load through hook C | find the real load path |
| Boot fails / freeze on load | the new code | GK16 |

Risk: **medium-low**: the same site and call as GK16 (which ran fine on the unit), 52 more bytes of the same kind
of code; only Hard Gate Mono's Key and Listen values can change. Recovery: **GK16** (or GK15 / GK11), footswitches
6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.

## Follow-up on GK17 (no new install): do the hooks run at all?

GK15's "user default / Favorite come back Off" proves hook B only if defaults store the added knobs at all
(never checked without a guard). The static call graph says save (`0x28106af4`) reaches the hooked packer and
load (`0x280fbea0` -> `0x28101608`) reaches the hooked unpacker, yet nothing fired on presets.

A. Hard Gate: Key **Self**, Listen **On**, save as the model's user default. Add a new Hard Gate: Key? Listen?
B. Same with Key **Guitar**, Listen **On**: new gate's Key? Listen?
C. Same two with a Favorite instead of the user default.

| A / B result | Means |
|---|---|
| A: Key Guitar | defaults load through hook C: the hooks do run; presets avoid them |
| A: Key Self, Listen Off; B: Key Guitar, Listen Off | defaults store the added knobs and hook B zeroes Listen: the cave code runs |
| B: Key Self | defaults don't keep the added knobs: GK15's B "pass" proved nothing; maybe no hook runs |

**Result 2026-11-24 (owner):** A: new gate Key Self, Listen Off; the user default could not be saved until another
knob changed ("the User Default save completely ignores Key Listen"). B: Key Guitar is saved and comes back,
Listen always Off. C (Favorites): the same, but a Favorite can always be saved / replaced.
Meaning: defaults keep the added knobs (Key), and hook B does run: it zeroes Listen in every block copy,
including the copy the unit compares with the stored default, so Listen alone doesn't count as a change.
So the cave code runs; preset save and load just don't reach hooks A and C at runtime, although the static call
graph says they should (and factory presets store Hard Gate Mono as item type 6, preset id 122, as assumed).
