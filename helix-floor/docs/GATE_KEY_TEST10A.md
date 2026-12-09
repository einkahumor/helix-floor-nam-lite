# Test build 10A: build 6 with only the gate's parameter data in the stock layout

Status: **PASSED on the unit 2026-11-23** (user: knobs and meter work). So the stock-layout rewrite is fine;
builds 7..9 broke on the member move or the additions. Next: [GATE_KEY_TEST10B.md](GATE_KEY_TEST10B.md).

Was: built 2026-11-23. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--relayout-test --tag GK10A` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY10A_TEST_GK10A.hxf`,
MD5 `be4b8f56cabbf67b3e12a7b460c62fc5` (log `build/build_gk10a.log`). Code: `floor/stage_gate_relayout.py`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator.

## Why

Builds 7, 8 and 9 (Key Low Cut / High Cut) all left every Hard Gate knob without audible effect, the gain
reduction meter dead too: the gate's parameter map doesn't run, while its members' own starting values load.
Build 6 worked. Build 7 did two big things at once: (1) moved the gate's members (two filters inserted)
and renumbered everything, (2) rewrote the gate's model blob into the stock layout with `model_blob.py`
instead of build 3's "append at the end" style. 10A tests (2) alone.

## What it is

Build 6, plus: the Hard Gate Mono's model blob (Entry 5 blob 11) read by `model_blob.py` and written
back in the stock layout. Nothing added, nothing renumbered:
- build 3's two appended values (Key's root defaults) move from after the sub list into the value region;
  the tree, map, init records, relocation list and sub list all shift by 4 words; every ref follows
- 655 words before and after; 447 words differ in position
- meaning checked unchanged (`model_blob.semantic`), stock rules hold, Key still drives root port 0

Decoded against build 6: only Entry 0 (the tag text and checksum) and Entry 5 blob 11 differ.

## On the unit

1. Boots, grey "GK10A".
2. Hard Gate Mono: **do the knobs change the sound?** Level first (easiest), then Open/Close/Hold/Decay,
   Key Self vs DI. Does the gain reduction meter move?

| Result | Means | Next |
|---|---|---|
| knobs work, meter moves (as build 6) | the stock-layout rewrite is fine; builds 7..9 broke on the member move / additions | 10B: the key filters written in build 3's append style |
| knobs dead, meter dead (as builds 7..9) | the rewrite itself breaks the map: something in the blob depends on where things sit | find what, offline; build 7's design stays |

Risk: low (build 6's content, only positions inside one blob change). Recovery: reinstall build 6;
footswitches 6 + 12 at power-on. Before installing other firmware: Headphones Monitor back to 1..3.
