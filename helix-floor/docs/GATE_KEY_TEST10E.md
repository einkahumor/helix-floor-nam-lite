# Test build 10E: 10D with map word 23 set by the stock rule

Status: **FAILED on the unit 2026-11-23** (knobs and meter dead): the filters' tree/sub entries or their init
records break it. Next: test 10F (docs/GATE_KEY_TEST10F.md).
Built `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--nomap-test --tag GK10E` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY10E_TEST_GK10E.hxf`,
MD5 `fe5bfa8947b05e0b387fa127193479ee` (log `build/build_gk10e.log`). Code: `stage_gate_keyfilt.py --no-map`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator.

## Why

10D (filters' tree, sub-list and init records; no knob map) failed, but it broke a stock rule: in all 786
stock blobs whose sub-list paths are single members, map word 23 equals the sub-list count. 10D had 2 with
4 entries. 10E is 10D with word 23 = 4; decoded, it differs from 10D only there (and in the tag).

Also surveyed, and 10E keeps them: no table in Entry 0 or 4 counts tree, sub-list or init-record entries
(Table 2 and the Entry 4 record count only parameters); blob header word 1 is no count; sub ordinals are tree
positions; tree order is the order paths first appear in the init records; every init-record path is in the tree.

## On the unit

Boot shows grey "GK10E", no new knobs. Hard Gate Mono: Level, Open/Close/Hold/Decay, Key Self vs DI, meter.

| Result | Means | Next |
|---|---|---|
| works | the filters' tree/sub/init records are fine with word 23 right; build 9 (word 23 = 4 too) fails in the knob map pieces | split those |
| dead | the tree/sub entries or the filters' init records break it | tree/sub only, filters set by Blob 0 init lists (10B's) |

Risk: low to medium. Recovery: reinstall build 6; footswitches 6 + 12 at power-on.
Before installing other firmware: Headphones Monitor back to 1..3.
