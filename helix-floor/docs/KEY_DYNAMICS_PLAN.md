# Key / sidechain on every dynamics block: what it takes (research, 2026-11-28)

Owner, 2026-11-28: Key / sidechain is planned for **every dynamics block, mono and stereo, except the Legacy
blocks**. **Hard Gate Stereo is next** after Hard Gate Mono is feature complete. Every safety measure (save, load,
paste, user default, exclusive Listen, Clear Listen) must cover all of them.
Offline only (stock 3.80.0, Entry 4 model DB, Entry 5 blobs, Blob 0 composites, Entry 0 Table 1). Nothing built.

## The models (stock 3.80.0)

The Helix "Dynamics" models are `HD2_Gate*` and `HD2_Compressor*`; the Legacy ones are `HD2_DM4*` (Blue Comp,
Blue Comp Treb, Red Comp, Tube Comp, Vetta Comp, Boost Comp): out of scope. 24 models = 12 x mono / stereo. Listen
index = stock value count + 3 (Key, Key Low Cut, Key High Cut, then Listen, as on Hard Gate Mono); preset id from
Entry 0 Table 1; cost = Table 1's DSP cost (hundredths of a per cent).

| Model | Preset id | Stock values | Listen index | Cost | Composite | Detector (stock) | Key fits like Hard Gate Mono? |
|---|---|---|---|---|---|---|---|
| Hard Gate Mono | 122 | 5 | 8 | 115 | `0x6000e0` | copy `[0]->[1]`, gate `0x23f0([0],[1])` | done (GK11..GK25) |
| **Hard Gate Stereo** | 127 | 5 | 8 | 218 | `0x600035` | sum L+R `0x89([0,1])->[2]`, gate `0x23f0` x2, the R one reads a copy `[2]->[4]` | **yes**: put the key into buffer 2 (after the sum, before the copy) and both gate halves hear it |
| Noise Gate Mono | 123 | 3 | 6 | 150 | `0x6000ed` | as Hard Gate Mono, primitive `0x2720` | yes |
| Noise Gate Stereo | 128 | 3 | 6 | 190 | `0x600042` | as Hard Gate Stereo, `0x2720` | yes |
| Horizon Gate Mono / Stereo | 597 / 598 | 4 | 7 | 300 / 500 | `0x60013c` / `0x60009f` | no separate detector input: `0x23a4([0])->[0]` after filters | **no**: needs a new DSP primitive (or a different sidechain design); last |
| Deluxe Comp Mono / Stereo | 119 / 124 | 7 | 10 | 175 / 297 | `0x6000ca` / `0x60001f` | detector `0x239d([0])->[1]` + 2 filters, gain `0x271a([0],[1])` | yes: key into the detector's input instead of `[0]` |
| LA Studio Comp Mono / Stereo | 120 / 125 | 6 | 9 | 578 / 1080 | **`0x6000cb` / `0x60001e`, shared with Red Squeeze** | `0x81c` -> filters -> `0x239d`, gain `0x2719` / `0x23f3` | yes, but the composite is **shared**: both models change together, or the composite is copied first (the NAM build already copies a composite: `0x6001c9` from `0x6001aa`) |
| Red Squeeze Mono / Stereo | 121 / 126 | 3 | 6 | 897 / 1223 | shared, as above | as above | as above |
| Kinky Comp Mono / Stereo | 476 / 477 | 5 | 8 | 535 / 1010 | `0x600118` / `0x600080` | `0x81c` -> filters -> `0x239d`, gain `0x2719` | yes |
| Rochester Comp Mono / Stereo | 557 / 558 | 8 | 11 | 450 / 900 | `0x600128` / `0x600093` | `0x2396`, `0x81c`, `0x239d`, gain `0x271a` | yes |
| 3-Band Comp Mono / Stereo | 367 / 368 | 12 / **13** | 15 / **16** | 400 / 800 | `0x6000fe` / `0x600056` (62 members) | three band filters, each its own `0x239d` + `0x271a` | possible: the key would go through the same band split (three detector inputs); the stereo one has an extra "Detector" knob, so its Listen is 16 |
| Autoswell Mono / Stereo | 361 / 362 | 6 | 9 | 180 / 215 | `0x6000fd` / `0x600055` | copy -> `0x2717` envelope | yes |
| Transient Shaper Mono / Stereo | 586 / 587 | 6 | 9 | 2150 / 3950 | `0x600139` / `0x60009b` | three transient detectors (`0x40d`, `0x225`, `0x2391`) | possible, but a sidechained transient shaper is of doubtful use: ask the owner before spending time |
| Ampeg Opto Comp Mono / Stereo | 651 / 652 | 4 | 7 | 600 / 950 | `0x60014d` / `0x6000ae` | `0x81c` -> filters -> `0x239d`, gain `0x2719` | yes |

Every model has its own preset id, and Listen indexes run 6..16: the model table (`listen_table_arm.py`, GK25) takes
all 24 rows (172 bytes of table + code), and hook H's quick filter (`B <= max index`) becomes 16. All indexes keep
Listen's value bytes under offset 256 (`body_off(16)` = 94).

## What each model needs (from Hard Gate Mono's history)

Per model, the same five pieces that took GK3..GK14 on Hard Gate Mono. Most of the work is making the stages
generic:
1. **Entry 4** (model DB): append Key (Self / Guitar), Key Low Cut, Key High Cut, Key Listen to the model's
   parameter list; Entry 0 Table 2 row (parameter count), Table 1 row (DSP cost: Hard Gate went 115 -> 170 -> 180).
2. **Blob 0 composite**: the Peek member on mono bus 8 (DI key), Low / High Cut biquads (`0x102`), ListenWrite,
   and the detector input re-pointed to the key buffer. Composite header word 1 = buffer count (all 457 stock
   composites). Shared composite (LA Studio / Red Squeeze): change both models together, or copy the composite.
3. **Entry 5 model blob** (the map): tree / sub entries for the new members, **map word 23 raised and the member
   table moved to the map's end** (`stage_gate_keyfilt.member_table()`), the knob map inputs; `model_blob.stock_rules()`
   on every rewritten blob (the hard-won rules in `docs/MAP_SETUP.md`). Builds 7..10F broke these rules on one model.
4. **Model table row** (`listen_table_arm.MODELS`): every guard covers the model with no hook change.
5. Labels: "Guitar" for Key = DI (`stage_key_label.py`: per model).

Code today is Hard-Gate-specific (`stage_gate_key2.py`, `stage_gate_keyfilt.py`, `stage_key_listen.py` assert Hard
Gate Mono's slot layout: "slot map is slots 1..8", `SLOT = 9`). The first job for Hard Gate Stereo is a per-model
spec (composite, detector member, detector input buffer, mono / stereo, stock value count) that those stages read,
with Hard Gate Mono as its first entry and a byte-identical rebuild of GK25 as the check.

## Hard Gate Stereo, concretely

- Composite `0x600035`, 10 members, header `[0, 5, 10]` (5 buffers):
  `0 in -> [0,1]`, `1 0x89 [0,1] -> [2]` (detector = L+R), `2 0x23f0 [1,2] -> [1]`, `3 0x80 [1]`, `4 copy [0] -> [3]`,
  `5 copy [2] -> [4]` (the detector, for the second gate), `6 0x23f0 [3,4] -> [3]`, `7 0x80 [3]`, `8 copy [3] -> [0]`,
  `9 out [0,1]`.
- Key: after member 1 (the sum), the DI Peek / Overwrite writes buffer 2 when Key = Guitar (as on Mono), the Low /
  High Cut filters run on buffer 2, ListenWrite reads buffer 2. Member 5's copy then hands the same key to the
  second gate. Key = Self keeps the stock L+R sum: stereo-aware with no extra code.
- Same parameter layout as Mono (5 stock values, Listen = 8), so the model table row is `(127, 8)`, and exclusive
  Listen across a Mono and a Stereo gate works through GK25's hook H as built (tested with mixed models).
- Cost: stock 218; Mono went +65 with the same members, so expect about 283.
- Risks: the stereo composite's buffer count / member table (MAP_SETUP rules), DSP memory per block, and
  the DSP0 system graph (unchanged: the DI key already goes over bus 8 to any number of blocks, GK6).

## Order suggested

1. Hard Gate Stereo (same shape as Mono). 2. Noise Gate Mono / Stereo (same shape, other primitive).
3. Deluxe, Kinky, Rochester, Opto, Autoswell (detector-input re-point). 4. LA Studio + Red Squeeze (shared
composite). 5. 3-Band (three detectors). 6. Transient Shaper (ask first). 7. Horizon Gate (new primitive).
Each model gets its own test build and the GK20..GK25 on-unit checks for that model.
