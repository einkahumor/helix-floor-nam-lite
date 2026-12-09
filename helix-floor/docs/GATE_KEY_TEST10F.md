# Test build 10F: 10B + the filters' tree and sub-list entries

Status: Cause found 2026-11-23 (docs/MAP_SETUP.md): the map's member table (word 10) overlapped map data.
Status: **FAILED on the unit 2026-11-23**: the gate passes no audio at all, meter dead (knobs untestable).
Reading: the unit *does* set up the new tree members: with no init records it overwrote the filters'
Blob 0 values (zeros, so the low-pass shuts the key and the gate never opens), and the map still died.
So adding members to the gate's tree is enough to kill the map; the init records are not the cause.
Ruled out offline after this: Entry 0 Table 2 fields beyond the parameter counts are the inline name and
flags; stock tree biquads with r1 = 0 are common (5446); build 6's Key writer targets the root (port 0), as
671 stock writers do.
Built `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--tree-test --tag GK10F` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY10F_TEST_GK10F.hxf`,
MD5 `13494e6b4f25014ae720a0f3c47148ca` (log `build/build_gk10f.log`). Code: `stage_gate_keyfilt.py --tree-only`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator.

## Why

10B passed (filters in the graph, set by Blob 0 init lists; gate blob only renumbered). 10E failed (build 9's
graph, filters set by init records in the gate blob, plus their tree and sub-list entries, word 23 = 4).
10F = 10B + only the filters' tree entries (slots 4, 5), sub-list entries (ordinals 3, 4) and word 23 = 4.
No init records for the filters. Decoded: differs from 10B only in blob 11 (and the tag).

Checked offline before this: stock's Low Cut/High Cut EQ biquads have no Blob 0 init lists either (set only by
init records), and the gate's graph records in 10B and 10E differ only in those init lists, so the graph
side does not explain 10E. Stock has tree members without init records (442 blobs).

## On the unit

Boot shows grey "GK10F", no new knobs. Hard Gate Mono: Level, Open/Close/Hold/Decay, Key Self vs DI, meter.

| Result | Means | Next |
|---|---|---|
| works | tree/sub entries are fine; the filters' init records in the gate blob break it | set the filters by Blob 0 init lists and add the knob map on top |
| dead | adding the filters to the tree / sub list breaks it | find why (e.g. what the unit does per tree member) |

Risk: low (10B plus 18 words of blob data). Recovery: reinstall build 6; footswitches 6 + 12 at power-on.
Before installing other firmware: Headphones Monitor back to 1..3.
