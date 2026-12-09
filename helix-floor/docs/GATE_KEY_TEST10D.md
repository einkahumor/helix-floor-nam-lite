# Test build 10D: 10C without the knob map pieces

Status: **FAILED on the unit 2026-11-23** (knobs and meter dead). Not conclusive: it left map word 23 at 2
with 4 sub-list entries, which breaks a rule all 786 simple stock blobs keep (word 23 == the sub-list count;
now in model_blob.stock_rules). Redone as test 10E (docs/GATE_KEY_TEST10E.md).
Built `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--nomap-test --tag GK10D` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY10D_TEST_GK10D.hxf`,
MD5 `20d85b7e3976ee62f68b1d389d48ce0e`. Code: `stage_gate_keyfilt.py --no-map`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator.

## Why

10B passed (member move, filters at Off via Blob 0 init lists). 10C failed (build 9's gate blob, Entries 0/4
as build 6). So something among build 9's gate blob additions kills the map. 10D splits them:

| Blob addition (build 9) | In 10D |
|---|---|
| tree entries for the filters (slots 4, 5) | **yes** |
| sub-list entries for them (ordinals 3, 4) | **yes** |
| the filters' init records (type 4 / 3, 19.9 / 20100 Hz, gain 0, Q 0.707) | **yes** |
| root defaults for slots 7, 8 | no |
| the map's two float inputs and two writers (to the filters' pid 2) | no |
| map word 23 2 -> 4 | no (stays 2, which covers every ordinal the map uses) |

Blob 0 (the graph) is build 9's/10C's: the filters have no Blob 0 init lists, so the init records above
are what set them (as in build 9). Entries 0 and 4 are build 6's (plus the tag). The map is build 6's word for
word apart from its path refs following the move (checked by the stage).

Seen offline, not yet a cause: every stock blob (862) has its relocation list in ascending order, map
entries before init-record entries. Build 6 already broke that (one map entry after the init records) and
worked; build 9 adds two more map entries at the end. 10D adds only init-record entries, so its order is
build 6's plus records at the end.

## On the unit

1. Boots, grey "GK10D". No new knobs; the filters run at their Off defaults.
2. Hard Gate Mono: Level, Open/Close/Hold/Decay, Key Self vs DI, the gain reduction meter.

| Result | Means | Next |
|---|---|---|
| knobs and meter work | the filters' tree/sub/init records are fine; the knob map pieces (inputs, writers, root defaults, word 23) break it | split those; also try the relocation list in stock order |
| knobs and meter dead | the tree/sub entries or the filters' init records break it | split: tree/sub only with Blob 0 init lists (10B's) |

Risk: low to medium (less added than 10C, which booted and passed audio). Recovery: reinstall build 6;
footswitches 6 + 12 at power-on. Before installing other firmware: Headphones Monitor back to 1..3.
