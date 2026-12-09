# Test build plan: Hard Gate Mono keyed by the dry guitar

Status: **PASSED on the unit 2026-11-17** (all checks under "On the unit" as expected: boots, other
presets unchanged, before-amp as stock, after a high-gain amp the hiss no longer holds the gate
open and playing/palm mutes key it from the guitar, Level/Hold/Decay as before, DSP load as before).
Built 2026-11-16. `build_floor2.py <stock> --phones-menu --gate-key-test` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY_TEST.hxf` (MD5
`9f965ceb3e2638f286b4ea5130e7af21`). Code: `floor/stage_gate_key.py`, `floor/test_gate_key.py`.
All build checks pass (KernelCheck, l6ia_verify ALL OK, guard and IR-title tests). The packed file
differs from the menu build only in Blob 0: member 1's record (now `0x2a94`, init [(1, 2)], DM 3,
out [1], no connections) and the 2 appended words; every other entry and blob is identical.
Background: [IDEAS_KEY_AND_CABS.md](IDEAS_KEY_AND_CABS.md).

Goal: prove that a gate block can take its key (detector) from the dry guitar input instead of its
own input. One model, one member record, no knob yet. Base: the current personal build
(`--phones-menu`), so the headphones options stay.

## The change

Hard Gate Mono (model 11, composite `0x6000e0`, used by no other model) today:

| Member | What | Buffers |
|---|---|---|
| 0 | block input | -> 0 |
| **1** | **tap: copy of the input = the key** | 0 -> 1 |
| 2 | gate core `0x23f0` (audio, key) | [0, 1] -> 0 |
| 3 | Level `0x80` | 0 -> 0 |
| 4 | block output | 0 -> |

Member 1 becomes a **Guitar_In** primitive (`0x2a94`, init 1 = 2, the guitar channel; DM 3, PM 0)
writing buffer 1. The record is copied from the stock Guitar_In in the path-input selector
(`0x600002` member 0), without its two connection records (those enable it by input selection; here
it's always on). Its init list `[1, 2]` is appended to Blob 0. Member count, order and numbering stay,
so the model blob (parameter map, paths, node tree) is untouched; the stage checks that nothing in
blob 11 points at member 1.

Why Guitar_In directly and not a bus: no change to either system graph, nothing to renumber, and
DSP0 already runs three Guitar_In instances (system graph m140, path-input selector, tuner input
selector), so another one is a normal case.

**Limit of this test: path 1 only (DSP0).** DSP1 (path 2) has no hardware inputs; a Guitar_In there
is untested. The final version will read the guitar from a bus written on both DSPs (DSP1 from link
channel 29); that's the next test.

All Hard Gate Mono blocks in all presets are keyed by the guitar in this build. Stereo Hard Gate,
Noise Gate and Horizon Gate are unchanged.

## Offline checks

- Stock bytes of the record being replaced (tap: flags 1, type 0, in [0], out [1]) and of the source
  Guitar_In record.
- `sharc_blob0_check`; the composite decodes with member 1 = `0x2a94`, out [1], init [(1, 2)], no
  connections; every other member byte-identical.
- No reference to member 1 (path `[2]`) in blob 11.
- DSP0 heap sums unchanged (block members aren't in the system-graph sums); the block's DM grows by
  3 words.
- KernelCheck, l6ia_verify, ARM guard and IR-title tests as every build; the default build and
  `--phones-menu` without the new flag stay byte-identical.

## Risk

| | |
|---|---|
| ARM | none |
| DSP | one member record in one block. Worst likely case: presets with Hard Gate Mono don't load that block (silence from that preset or the block missing). Other presets unaffected |
| Recovery | delete the block / pick another preset; or reinstall the menu build; footswitches 6 + 12 at power-on if ever needed |

Overall: **low**.

## On the unit

Headphone level low. Use path 1 only.

1. Boots; presets without Hard Gate Mono sound as before.
2. Hard Gate Mono **before** the amp: works much like stock (its input is the guitar anyway).
3. Hard Gate Mono **after** a high-gain amp (or a fuzz): with the guitar's volume down, the amp's hiss
   no longer holds the gate open; playing opens it, and palm mutes close it tightly. The DI is much
   quieter than an amp's output, so lower Open/Close Threshold (start around -50 dB) is expected.
4. Level, Hold and Decay act as before.
5. DSP load as before (expected: unchanged).
6. Don't put it on path 2 in this build.

Before installing other firmware: Headphones Monitor back to 1..3 (from the menu build).
