# Test build 7 plan: Key Low Cut / Key High Cut on the Hard Gate

Status: **FAILED on the unit 2026-11-23**, replaced by build 8 ([GATE_KEY_TEST8.md](GATE_KEY_TEST8.md)).
User: everything else fine, but the Hard Gate ignored every knob: stuck on its defaults, Key apparently on DI,
Hold apparently at 800 ms; the names "Key Low Cut" / "Key High Cut" too long. Cause (found offline): the
rewritten gate blob shared value arrays between init-record values and paths (the root path `[0]` with a root
default 0; the high-pass path `[4]` with its type 4; ordinal 3 with the low-pass's type 3). No stock blob ever
does that (each value array is used by exactly one init record and nothing else). Fixed in build 8, which
still failed: the real cause was map header word 23, fixed in build 9 ([GATE_KEY_TEST9.md](GATE_KEY_TEST9.md)).

Was: built 2026-11-23. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--key-filters --tag GK7` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY7_TEST_GK7.hxf`, MD5
`b618f04ef8b2de9e9be1c6511c342c9b` (log `build/build_gk7.log`). Code: `floor/stage_gate_keyfilt.py`,
`floor/model_blob.py`. All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests;
`--bus-peek --tag GK6` still gives build 6's MD5. Decoded from the packed file against build 6: Entries 1-3
and 6-15 identical; Entry 0: 10 bytes (header checksum, the cost 115 -> 170, the three counts 6 -> 8, the tag
digit twice); Entry 5: Blob 0 (the gate's new table appended, its header pointing at it) and blob 11 only
(655 -> 1043 words: the map's tables are re-appended, as build 3 did, leaving the old copies unused).
Found while building: besides the writers, the gate's map has one more node holding a path, op 2 `{1, core}`
(it reads the core, probably for the block's status); it follows the core to slot 6 (checked).

Tag `GK7`. Builds on build 6 (passed on the unit,
[GATE_KEY_TEST6.md](GATE_KEY_TEST6.md)).

## What you get

Two new knobs on Hard Gate Mono, after Key:

| Knob | Range | Default | Shown |
|---|---|---|---|
| **Key Low Cut** | Off (19.9 Hz) .. 1000 Hz | Off | "Key Low Cut" (short "Key LoCut") |
| **Key High Cut** | 1000 Hz .. Off (20.1 kHz) | Off | "Key High Cut" (short "Key HiCut") |

They filter **only what the gate listens to** (the key), Self or DI, never the audio that passes
through. Ranges, the Hz display and "Off" at the ends are the stock EQ "Low Cut/High Cut" block's.

## How stock does it (offline, stock 3.80.0)

- The stock filter primitive is **`0x102`, a biquad**: pid 1 type, 2 frequency, 3 gain, 4 Q, set by the
  model blob's init records and written by its parameter map. DM 9, PM 4 a member.
- Across every stock blob, a Low Cut knob drives a **type 4** biquad's frequency directly 178 times and
  a High Cut knob a **type 3** 179 times, both with Q 0.707 (a 12 dB/octave high-pass and low-pass).
  So that's what the key gets: one of each, the knob straight to pid 2, no other map nodes.
- Stock filters stay in at "Off" (19.9 Hz / 20.1 kHz), as here: at those ends a 12 dB/oct filter
  doesn't change what a gate hears.

## Changes against build 6

### The gate's graph (Blob 0, Hard Gate Mono `0x6000e0`)

| Member | Build 6 | Build 7 |
|---|---|---|
| 0 | input | input |
| 1 | tap: own signal → buffer 1 (the key) | same |
| 2 | Peek bus 8 → buffer 1 (enabled by Key = DI) | same (the bus keeps the **unfiltered** DI) |
| **3** | | **`0x102` high-pass, buffer 1 → 1** (Key Low Cut) |
| **4** | | **`0x102` low-pass, buffer 1 → 1** (Key High Cut) |
| 5 (was 3) | gate core [0 audio, 1 key] → 0 | same |
| 6 (was 4) | Level | same |
| 7 (was 5) | output | same |

The two new members are copies of the stock EQ block's biquad members (`0x6000d2`), with the gate's
key buffer as input and output. No system graph changes.

### The gate's model blob (Entry 5 blob 11)

- Node tree: the core and Level move to slots 6 and 7, the filters get slots 4 and 5.
- Init records: high-pass type 4, 19.9 Hz, gain 0, Q 0.707; low-pass type 3, 20100 Hz, gain 0, Q 0.707;
  root defaults for slots 7 and 8 (19.9, 20100).
- Map: two float inputs (slots 7, 8), each with one writer to its filter's pid 2.
- Sub list: the two filters, as stock lists every tree member.
- **Written in the stock layout.** A new `floor/model_blob.py` reads a blob into parts and writes it back
  in the layout all 862 stock blobs use. Self-test: every stock blob comes back word for word. Build 3's
  values appended after the sub list (gate blob) move into the value region, every ref following them;
  the meaning is checked unchanged.

### Entry 4 (model database)

Two float parameters on `HD2_GateHardGateMono` (slots 7, 8), copied from the EQ Low Cut/High Cut block's
`LowCut`/`HighCut` (type, min, max, default, Hz display, Off at the end) with their own names:
`KeyLowCut`, `KeyHighCut` (+ `State` records), display names above.

### Entry 0 (main program)

- The gate's UI Model Info row: 6 → 8 parameters.
- Its Static Model Table DSP cost: **115 → 170** (a biquad is about 26 by the stock EQ block's 217 for 7
  biquads and a Level). So the unit allows a little less on a DSP with Hard Gates on it, as it should.

## Checks in the build

- Stock first: the donor members and params as above, the gate as build 6 left it.
- Graph: the members as in the table; the new ones are exactly the donor's records apart from index, buffer
  lists; the others unchanged apart from index; Blob 0 relocation check.
- Model blob: Key still drives root port 0 (both values); the new writers reach `0x102` members at pid 2;
  every stock writer still reaches the same member type; init records as above; meaning unchanged apart
  from the additions.
- Entry 4: other models' parameters unchanged; the gate's stock parameters and Key unchanged.
- `--bus-peek --tag GK6` still gives build 6's MD5.
- KernelCheck, l6ia_verify, guard and IR-title tests; decoded from the packed file.

## Risk

| | |
|---|---|
| ARM | low: two parameters and a cost, by the same route as Key (build 3, works) |
| DSP | none new in code: stock biquads, stock layout |
| Model blob | the rewrite into the stock layout and the new tree entries are new to this project; the self-test covers the format, not the firmware's reading of it. A mistake shows when a Hard Gate is added or a preset with one loads (block silent, odd values, or a crash) |
| Presets | older presets load with both Off. HX Edit doesn't know the new knobs: a whole-preset rewrite from HX Edit resets them to Off (as with Key) |
| Recovery | reinstall build 6; footswitches 6 + 12 at power-on |

Overall: **low to medium.**

## On the unit

Headphones low. A Hard Gate, Key Self first, then DI.

1. Boots, grey "GK7". A preset with a Hard Gate loads as in build 6 (both new knobs Off).
2. The knobs show as Key Low Cut / Key High Cut, in Hz, with Off at the ends.
3. **Low Cut:** Close/Open set so palm-muted low notes open the gate. Raise Key Low Cut to ~500 Hz: low
   notes open it later or not at all; high notes much less affected.
4. **High Cut:** set Key High Cut to ~1 kHz: the pick attack and fizz count less; high notes need more
   level to open.
5. Both Off: the gate behaves exactly as build 6.
6. The same with Key DI, and two DI gates with different cuts on one path: each follows its own filters
   (the bus carries the unfiltered DI).
7. The audio through the gate doesn't change tone with either knob (only its opening and closing).
8. Save, power-cycle: the values come back. An older preset: both Off.
9. Quick regression: FX Send/Return, USB, headphones options.

Before installing other firmware: Headphones Monitor back to 1..3.
