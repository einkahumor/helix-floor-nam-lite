# Test build 10B: build 6 with only the key filters' member move

Status: **PASSED on the unit 2026-11-23** (user: the Hard Gate works as it should); Key DI rechecked 2026-11-24 and **works**
(a silent DI key that day turned out to be the guitar plugged into Aux instead of Guitar In). So moving the members and
inserting the filters is fine; builds 7..9 broke on (b) or (c). Next: [GATE_KEY_TEST10C.md](GATE_KEY_TEST10C.md).

Was: built 2026-11-23. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--move-test --tag GK10B` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY10B_TEST_GK10B.hxf`,
MD5 `284039d6589bd12b0caae5ef1f3eadc5` (log `build/build_gk10b.log`). Code: `stage_gate_keyfilt.py --move-only`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator;
`--key-filters --tag GK9` still gives build 9's MD5.

## Why

10A passed: the stock-layout rewrite is fine. Builds 7..9 did two more things, and 10B tests the first alone:

| | In 10B |
|---|---|
| (a) **two filters inserted into the gate's graph**, core/Level/output moved from members 3/4/5 to 5/6/7, every reference renumbered | **yes** |
| (b) new tree and sub-list entries, the filters' init records, knob nodes in the map, root parameters 7 and 8, map word 23 | no |
| (c) the two knobs in the model database; the main program's counts 6 -> 8 and cost 115 -> 170 | no |

## What it is

Build 6, plus:
- **Blob 0:** the gate composite as build 9's (in, tap, Peek, high-pass, low-pass, core, Level, out), but each
  filter carries its own settings as a Blob 0 init list `{1 type, 2 Hz, 3 gain, 4 Q}`, the way 1,649 stock
  biquads are set up (no tree entry, no init records). Both at **Off**: high-pass type 4 at 19.9 Hz,
  low-pass type 3 at 20,100 Hz, Q 0.707.
- **The gate's model blob:** only the renumbering: tree slots, init records, map writers and the meter's op 2
  node, sub list, core 4 -> 6 and Level 5 -> 7. Nothing added. Checked: same meaning as build 6 once paths
  are moved; stock rules hold; Key still drives root port 0.
- Entries 0 and 4 unchanged (6 knobs, cost 115; the two biquads run uncounted, about 55 cycles on a
  16-sample block, fine for a test).

Decoded against build 6: Entry 0 only the tag; Entry 5 only Blob 0 and blob 11.

## On the unit

1. Boots, grey "GK10B". No new knobs (there are none in this build).
2. Hard Gate Mono: Level, Open/Close/Hold/Decay, Key Self vs DI; the gain reduction meter.

| Result | Means | Next |
|---|---|---|
| knobs and meter work, gate as build 6 | the member move is fine; (b) or (c) breaks it | 10C: add (b) and (c) separately |
| knobs and meter dead | the member move / inserted biquads break the map | look at how the firmware ties map paths to members, offline |
| gate behaves oddly (always open, never opens) but knobs work | the in-place filters on the key misbehave | look at the biquad on buffer 1 -> 1 |

Risk: low to medium (graph change as in builds 7..9, which booted and ran). Recovery: reinstall build 6;
footswitches 6 + 12 at power-on. Before installing other firmware: Headphones Monitor back to 1..3.
