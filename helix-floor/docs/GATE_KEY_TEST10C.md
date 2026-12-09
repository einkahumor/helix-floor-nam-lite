# Test build 10C: build 9 without its model-database and main-program changes

Status: **FAILED on the unit 2026-11-23** (user: the parameters change nothing again, as builds 7..9). So
(b), the blob additions, break it; (c) is not needed for the failure. Next: test 10D (docs/GATE_KEY_TEST10D.md).
Built `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--blob-test --tag GK10C` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY10C_TEST_GK10C.hxf`,
MD5 `1effba28e1255795d1c66103c2b29c10` (log `build/build_gk10c.log`). Code: `stage_gate_keyfilt.py --blob-only`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator.

## Why

10A (stock-layout rewrite) and 10B (member move, filters inserted) both passed. What builds 7..9 still add:

| | In 10C |
|---|---|
| (b) the gate's model blob additions: tree + sub-list entries for the filters, their init records, the two knob inputs and writers in the map, root defaults 7 and 8, map word 23 = 4 | **yes** (build 9's exactly) |
| (c) Entry 4: the two parameters (+ State records); Entry 0: Table 2 counts 6 -> 8, Table 1 cost 115 -> 170 | no (build 6's) |

Decoded: Entry 5 identical to build 9's; Entry 4 identical to build 6's; Entry 0 = build 6's + the tag.

Checked offline first, no rule found: stock orders init records freely (root records mixed with member
records in 298 blobs, kind-2 records anywhere), so build 9 appending the filters' records after Key's
kind-2 record is stock-like.

## On the unit

1. Boots, grey "GK10C". **No new knobs** (the unit doesn't know them; the filters stay at their Off
   defaults from the init records).
2. Hard Gate Mono: Level, Open/Close/Hold/Decay, Key Self vs DI, the gain reduction meter.

| Result | Means | Next |
|---|---|---|
| knobs and meter work | (b) is fine; (c) breaks it (ARM side: the parameter records, Table 2 counts or the cost) | split (c) |
| knobs and meter dead | (b) breaks it | split (b): e.g. filters' tree/init records alone vs the knob map pieces |

Risk: low to medium (graph and blob exactly as build 9, which booted and passed audio). Cost stays 115
while two biquads run: fine for a test. Recovery: reinstall build 6; footswitches 6 + 12 at power-on.
Before installing other firmware: Headphones Monitor back to 1..3.
