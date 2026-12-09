# Test build 9: Key Low Cut / High Cut on the Hard Gate (map word 23 fixed)

Status: **FAILED on the unit 2026-11-23** (knobs and meter dead, as 8). Cause found by
reading the DSP's map setup: the member table (map word 10) overlapped map data; see docs/MAP_SETUP.md. Fixed in build 11.
Status: **built 2026-11-23, not flashed.** `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--key-filters --tag GK9` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY9_TEST_GK9.hxf`,
MD5 `4977ba1579dc6ec48edfb6229e3ae68a` (log `build/build_gk9.log`). All build checks pass, plus KernelCheck,
l6ia_verify ALL OK, guard and IR-title tests; build 6 still rebuilds to its MD5.

Design as build 7 ([GATE_KEY_TEST7.md](GATE_KEY_TEST7.md)); build 8's changes kept
([GATE_KEY_TEST8.md](GATE_KEY_TEST8.md): separate value arrays, names "Low Cut" / "High Cut").

## What builds 7 and 8 did on the unit

The display took every value, but none reached the sound, Level included. The gate ran on its members' init
values: Hold about 800 ms (the core's init 1.0 s, clamped), Key acting as DI. So the parameter map never ran.

## Cause: map header word 23

The map header's word 23 is how many sub-list members the map can address (the sub list gives each tree member
an ordinal). Across all 862 stock blobs it is never below the highest ordinal any map path has (786 blobs: equal
to the sub-list count; the rest above the highest used). Builds 7 and 8 added two sub-list members (the filters,
ordinals 3 and 4) and two writers to them, but left word 23 at 2. Most likely the firmware sizes the map's
member table from it, finds writers past the end and drops the whole map. Inferred from stock, not proven
on the unit.

(Map word 19 was checked too: it counts op-3 nodes, 667 of the 690 stock blobs where it isn't 0; the gate has none.)

Fix: word 23 = 4 (the sub-list count). `model_blob.stock_rules()` checks the rule on every blob, and the build
asserts it on the gate: stock 862 of 862 pass, build 6 passes, build 8's gate blob fails. Build 9 against
build 8: exactly that one word (blob 11 word 120: 2 -> 4) and the tag.

## Risk

Low to medium. If the knobs are still dead, next suspects: the tree order or the in-place filters; go back
to build 6. Recovery: reinstall build 6; footswitches 6 + 12 at power-on.

## On the unit

1. Boots, grey "GK9".
2. **Every stock gate knob changes the sound again**: Level (easiest to hear), Open, Close, Hold, Decay;
   Key: Self vs DI (the block before/after the amp sounds different on Self).
3. The new knobs read "Low Cut" / "High Cut", in Hz, Off at the ends.
4. Build 7's steps 3-9 (Low Cut ~500 Hz, High Cut ~1 kHz, both Off = build 6, DI and two gates, tone
   unchanged, save and power-cycle, regression).

Before installing other firmware: Headphones Monitor back to 1..3.
