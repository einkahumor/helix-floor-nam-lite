# Test build 8: Key Low Cut / High Cut on the Hard Gate (build 7, fixed)

Status: **FAILED on the unit 2026-11-23**, replaced by build 9 ([GATE_KEY_TEST9.md](GATE_KEY_TEST9.md)).
User: the display takes every value, but none reaches the sound (Level included); the gate works on its
members' init values (Hold about 800 ms, Key acting as DI). So the shared-array fix below was not the cause
(it stays: it is still the stock rule). Real cause: map header word 23 (build 9).

Was: built 2026-11-23. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--key-filters --tag GK8` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY8_TEST_GK8.hxf`,
MD5 `e5ae5980a99b8f0bb4ce2e11bdca8df7` (log `build/build_gk8.log`). All build checks pass, plus KernelCheck,
l6ia_verify ALL OK, guard and IR-title tests; `--bus-peek --tag GK6` still gives build 6's MD5.

Same design as build 7 ([GATE_KEY_TEST7.md](GATE_KEY_TEST7.md)); two changes.

## 1. The fault: shared value arrays (build 7 ignored every gate knob)

On the unit build 7's Hard Gate ignored all its knobs and ran on its members' init values (Hold apparently at
its maximum, Key apparently on DI). Comparing build 7's gate blob against all 862 stock blobs:

| Rule (every stock blob) | Build 7 |
|---|---|
| each init record's value array is used by exactly that record | value arrays shared between records |
| a value array is never also a path or a sub-list ordinal (paths and ordinals do share with each other) | root path `[0]` = a root default 0; high-pass path `[4]` = its type 4 (and an ordinal); ordinal 3 = the low-pass's type 3 |
| no array goes unused | old path arrays left unused |

`model_blob.array()` reused any array with equal values. Most likely the firmware rewrites path arrays when it
sets the block up (or converts values in place), so the shared root path broke, and every knob reaches the gate
through the root. This is the most likely cause, found by comparing the files offline, not proven on the unit.

Fix (`floor/model_blob.py`): `value_array()` always makes a new array for an init record's value; `array()`
(paths, ordinals) reuses only arrays that no init record uses as its value; `dump()` drops unused arrays;
`stock_rules()` checks all three. The build asserts them on the gate blob, and the self-test (`python
model_blob.py <file>`) now applies them to every blob: stock 862 of 862 pass, build 6 passes, build 7's gate
blob fails all three (so this check would have caught build 7).

## 2. Names

The knobs use the EQ Low Cut/High Cut block's own display strings: **"Low Cut"** and **"High Cut"** (short
"Hi Cut"), Hz, Off at the ends. Internal names stay `KeyLowCut` / `KeyHighCut`.

## Against build 7

Entry 5: only the gate's blob (1043 -> 1057 words: the separate value arrays). Entry 4: the two display names
(12 bytes shorter: two fewer new strings, the rest moves). Entry 0: the tag. Graph, cost, everything else the
same as build 7.

## Risk

Low to medium, as build 7. If the knobs are still dead, the cause is elsewhere in the gate blob rewrite
(next suspects: the tree order, the order of the relocation list); then go back to build 6.
Recovery: reinstall build 6; footswitches 6 + 12 at power-on.

## On the unit

As build 7's list (GATE_KEY_TEST7.md, "On the unit"), and first of all:

1. Boots, grey "GK8".
2. **Every stock gate knob works again**: Open, Close, Hold, Decay, Level change the sound; Key switches
   Self/DI.
3. The new knobs show as "Low Cut" and "High Cut", in Hz, Off at the ends.
4. Then build 7's steps 3-9 (Low Cut ~500 Hz, High Cut ~1 kHz, both Off = build 6, DI and two gates,
   tone unchanged, save and power-cycle, regression).

Before installing other firmware: Headphones Monitor back to 1..3.
