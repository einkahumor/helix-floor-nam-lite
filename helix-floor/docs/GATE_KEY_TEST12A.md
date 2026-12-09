# Test build 12A: build 11's gate, without the knobs in the main program

Status: **flashed 2026-11-24, DI result void**: the guitar was in Aux, not Guitar In (the DI key reads Guitar In).
**Not needed:** build 11 passed with the guitar in Guitar In (2026-11-24), so there was nothing to bisect.
The `--blob-test` flag can be dropped when the test flags are cleaned up. Was: built 2026-11-24. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--blob-test --tag GK12A` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY12A_TEST_GK12A.hxf`,
MD5 `4e2a38d9a58a5d4bc1059658c748cce1` (log `build/build_gk12a.log`). Code: `stage_gate_keyfilt.py --blob-only`
(the old 10C mode, which now includes `member_table()`). All build checks pass: KernelCheck, phones-menu,
bus-peek simulator, l6ia_verify ALL OK, guard and IR-title tests.

## Why

Build 11 (GATE_KEY_TEST11.md): knobs, meter and filters work, but **Key DI gives a silent key**: on both
paths, with any thresholds and filter settings, from a fresh block too; Self works, also after DI.
10B (same Blob 0 graph, same DSP code, Key DI tested and working) differs from 11 in two halves:

| | 12A |
|---|---|
| the gate's model blob: filter init records, knob inputs/writers, root defaults 7/8, map word 23 = 4 + member table | **as build 11** |
| Entry 4 (KeyLowCut / KeyHighCut parameters) and Entry 0 (counts 6 -> 8, cost 115 -> 170) | **as build 6 / 10B** |

Decoded: against build 11, only Entries 0 and 4 differ; against 10B, Entry 0 differs only in the tag (8 bytes),
Entry 5 only in Blob 0 (the filters' init lists, as 11) and blob 11.

## On the unit

1. Boots, grey "GK12A". The Hard Gate shows only its 6 stock-plus-Key knobs (no Low Cut / High Cut); the
   filters sit at Off (their defaults from the blob).
2. Key Self: works as in 11. Key DI (thresholds low): does the meter move, does the gate open on playing?

| Result | Means | Next |
|---|---|---|
| DI works | the main program's side (8 parameters, the new records or the cost) breaks DI | split Entry 4 vs Entry 0 |
| DI silent | the gate's model blob breaks DI | split pins / root defaults / knob map |

Risk: low to medium (build 11's blob, which runs; Entries 0, 4 as build 6). Recovery: reinstall build 11 or 6;
footswitches 6 + 12 at power-on. Before installing other firmware: Headphones Monitor back to 1..3.
