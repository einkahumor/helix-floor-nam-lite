# Ideas: DI-keyed gates/comps, cab settings that stick, linked dual cabs

Status: **feasibility look, 2026-11-16, offline only.** Nothing built. Data from the stock Floor
3.80.0 file (Entry 4 model database, Entry 5 graph library), dumped with `entry4_blob.parse_composite`.

## 1. Gates and compressors keyed by the dry guitar (DSP work)

### What the blocks already do

The gate and compressor cores already take a separate **key (sidechain) input**. The stock blocks
just feed it a copy of the block's own input:

| Model | Composite | Key today | Core |
|---|---|---|---|
| Hard Gate Mono (11) | `0x6000e0` | m1 tap: buffer 0 -> 1 | m2 `0x23f0` in [0 audio, 1 key] -> 0 |
| Noise Gate Mono (72) | `0x6000ed` | m1 tap: buffer 0 -> 1 | m2 `0x2720` in [0, 1] -> 0 |
| Hard Gate Stereo (293) | `0x600035` | m1 `0x89`: L+R -> buffer 2 (mono key, shared) | m2, m6 `0x23f0` |
| Noise Gate Stereo (294) | `0x600042` | same | m2, m6 `0x2720` |
| Horizon Gate (187/478) | `0x60013c`/`0x60009f` | no separate key: detector inside `0x23a4` | not keyable this way |

The compressors are the same shape: `0x271a`/`0x2719`/`0x2710` cores have 2 inputs, audio and
sidechain (hxtra `docs/research/sharc/cores/compressors.md`), some with filters on the sidechain.

### Where the dry guitar is

- DSP0: `Guitar_In` (`0x2a94`, init 2) runs in the system graph (m140, sent on **link channel 29**)
  and again inside each path-input selector (`0x600002` m0). So several instances are normal.
- DSP1: no hardware inputs; it gets everything over the link. Channel 29 can be received more than
  once (as the returns were for the headphones work).
- Neither DSP writes the guitar to a bus today. DSP0's mono buses 4..8 hold returns 1-4 and Mic;
  DSP1's mono buses 0..7 hold link channels 20..27.

### Plan in outline

1. System graphs: DSP0 writes the guitar to a free mono bus K (`0x25e6`); DSP1 receives channel 29
   and writes the same bus K. A block then finds the DI on bus K whichever DSP it runs on.
   Cost: 1-2 members per DSP, a few DM words, PM 0 (DSP1 PM is at its limit; DM headroom is small
   after the headphones work, to be counted).
2. In the gate composites, the key comes from a mono bus read (`0x2618`, bus K) instead of the tap
   (stereo: instead of the L+R mix).
3. A new **Key** knob per model: **Self / DI, a switch** (user's decision 2026-11-17; the blend
   below was considered and dropped). Presets without it load as Self (stock).
   Dropped idea: a **blend**, 0% = Self (stock) .. 100% =
   DI, not a switch. Build: keep the tap (self -> buffer 1), DI -> buffer 2, a 2-input mixer
   (`0x89`, the primitive the stereo gates use for L+R and the comps for Mix) [1, 2] -> 1 before the
   core, driven like a stock Mix knob (copy its parameter-map nodes). Members shift by 2, so the model
   blob's paths and tree are renumbered (done before for the headphones). Note: after an amp the
   self signal is far louder than the DI, so the blend isn't even across the knob's travel. Originally:
   a switch (Self / Guitar), with hxtra's knob-adding method and the parameter-map
   logic from the headphones menu. Presets saved without it load as Self, i.e. stock.

4. **More keyed blocks per DSP** (2026-11-18): a bus read empties the bus, so each keyed block writes
   the unfiltered key back to bus 8 (pass-along), and each system graph drains bus 8 right before its
   writer. See GATE_KEY_TEST2.md.
5. **Key Low Cut / High Cut** (filters on the key before the core, after the write-back) and **Key
   Listen** (Off/On: a copy of the key to the block's output). Listen is a normal knob with default Off
   first (a knob push resets it). Later: hold-to-listen on the parameter knob's push (ARM: find the
   Floor's knob press/release handling; release events exist at the input layer).
   **Hard requirement (user, 2026-11-22): a preset must never be saved with Listen On.** Until the
   ARM save guard exists, a Listen build is a test build only. The guard: in the preset save path,
   force every Listen parameter to Off in what gets written, for every snapshot's value too, whatever
   the controllers or snapshot assignments say. Hold-to-listen alone doesn't satisfy it (snapshots,
   controller assigns, saves from HX Edit); the save guard does. Research first, offline: the Floor's
   save path and where the block parameter values and snapshot values are when it serializes.

Order: a test build first with Hard Gate Mono always keyed by the guitar (no knob), to prove bus K on
both DSPs. Then the knob, then Noise Gate, stereo versions and compressors one by one.

Open: which mono bus numbers are free (the bus table size); whether a DSP1 slot sees this
block's bus K or the previous block's (16 samples, 0.33 ms: harmless for a gate); how HX Edit
treats an extra knob (hxtra's compressor knobs are the precedent, check HX_EDIT_DROPS_NAM.md).

## 2. Cab settings that survive a cab change, and 3. linked dual cabs (ARM work)

### What the data says

- All 92 new cabs (`HD2_CabMicIr_*`) share one parameter set, same names and slots: Mic 1, Position 2,
  Distance 3, Angle 4, Low Cut 10, High Cut 11, Level 12 (+ IrData). So "keep the values" needs no
  translation between cabs.
- Their **defaults differ per cab**: 44 distinct sets of Position/Distance/Angle/Low Cut/High Cut
  across the 92. That's the reset you see when browsing.
- A dual cab is one block holding two cab models (the browser item is
  `{kind, model, second model}`, hxtra's model-browser notes; harnesses `HD2_AppCabHarnessDual`).

### What it would take

Both are changes to the main program (Entry 0, ARM), in the routine that loads a model into a block
and writes its defaults. Not yet found on the Floor (hxtra's notes are for the Stomp's program).

- **Keep settings**: when the block's model changes from one cab to another, compare each of
  Mic/Position/Distance/Angle/Low Cut/High Cut/Level with the **old cab's default**. If all are
  still default (untouched), load the new cab's defaults as now; otherwise keep the current values.
  No extra state is needed. (Alternative: per parameter.)
- **Link cabs in a dual**: a setting (probably a Global Settings preference, Off by default). When on,
  choosing cab A also sets cab B's model (and the other way round), leaving both sides' mic settings
  alone (with the rule above).

Open: whether HX Edit sends a model change and lets the unit fill in defaults, or sends every value
itself. In the second case the change works only when browsing on the Floor.

Order: research only first (find the model-change routine and the dual-cab model setter in Entry 0,
no flash), then a build for "keep settings", then the link.

### Variant: a "Cab > Dual Mic" block (user idea, 2026-11-16)

One cab, two mics with their own settings. Best built as an ordinary dual cab with the **same cab on
both sides**, not as a new block kind:

- **The link rule**: in a dual cab block whose two cabs are the same model, choosing a cab on either
  side sets both. Mic settings stay per side (with the keep-settings rule).
- **Browser**: a third Cab subcategory "Dual Mic" whose items are `{dual kind, X, X}`, one per cab
  (the browser item already carries a model and a second model). Entry 0 list and count tables,
  as hxtra's browser edits.
- Presets store it as a normal dual cab, so no preset format change, stock firmware and HX Edit
  read it fine, and DSP cost is a stock dual's.
- The block needs a **marker saved with the preset** so the firmware knows Dual Mic from Dual (the
  user's requirement: "same cab twice" alone is too ambiguous). Constraint (hxtra
  `HX_EDIT_DROPS_NAM.md`): HX Edit sometimes rewrites the whole preset from its own model list. It
  drops blocks whose model it doesn't know, clamps values to its own ranges, and the unit drops the
  **whole preset** if a value's type doesn't match. Candidates:
  1. **A "Link" knob (Off/On) added to the cab models** (hxtra's knob-adding method). Visible,
     switchable, and gives a way to unlink. Dual Mic = a dual with Link On. Risk: HX Edit doesn't
     know the knob, so a whole-preset rewrite may lose it, or (worst case) the unit may refuse that
     preset. Must be tested on the unit before relying on it.
     **Tested 2026-11-18** with the gate's Key knob (GATE_KEY_TEST2.md step 8): a block drag in HX Edit
     keeps the preset but resets the added knob to its default. So a Dual Mic block would turn back
     into a plain dual (Link Off, same cab both sides) whenever HX Edit rewrites the preset. Editing on
     the Floor, or in HX Edit without rewrites, keeps it.
  2. **A new model id for the Dual Mic block.** Cleanest on the unit, but HX Edit would drop the
     block on a whole-preset rewrite (as with NAM). No.
  3. **A hidden flag in a value HX Edit keeps as is** (e.g. an inaudible fraction in one of side B's
     float values). Survives HX Edit if it writes the value back unchanged; fragile, and turning
     that knob on the unit must keep the flag.
  First step: see how the Floor stores a dual cab block in a preset (tonepush decodes device
  presets: block keys 24 model, 11 values, 12 paired cab values) and what HX Edit writes back for it.
- Still ARM work in the same model-change routine, plus the browser tables. Not a DSP model: the cab
  IR (`IrData`) is chosen by the main program from Mic/Position/Distance/Angle, one per cab, so a
  single model with two mic sets would need far more ARM changes.

## 4. Move a block between DSPs (owner idea, 2026-12-03; for later, nothing looked at yet)

Stock won't let a block be moved (Action, drag) from one path / DSP to the other, **even with only one block in the
preset** (owner; the same on GK31, both directions), so it is a blanket rule, not a load check. **Copy / paste between DSP 0 and 1 works both ways**
(owner), so the cross-DSP part (state, load check) already exists in the paste. Wanted: allow the move, and refuse it only when the other DSP really lacks the load for
that block. Starting points: the per-model DSP cost in Entry 0's Table 1 (the gate's 170 -> 180 in GK13), the load
check stock already does when adding a model (models that don't fit are refused) and when pasting; so a move can likely be
done as copy -> paste on the other path (its own load check) -> remove the original, reusing stock code. To find:
where the move is refused (the Action panel's move / drag code), what it checks, and whether a block's state (e.g.
NAM model, IR, Listen guards) survives a paste onto the other DSP.

## Overall

| Idea | Kind | Risk | Confidence it can be done |
|---|---|---|---|
| Gate keyed by guitar | DSP graph + model data, the methods already used for headphones and hxtra knobs | medium | high |
| Comps keyed by guitar | same, per model | medium | high (per model, some sidechain filters) |
| Cab settings kept | ARM code | medium | unknown until the routine is found |
| Dual cab link | ARM code + a setting | medium | unknown until the routine is found |

## Block-input tap to USB 8 (owner's idea, 2026-12-07; parked: "Not now")

Purpose: the selected block's input on USB 8, so the Pi editor can show a live spectrum (FFT on the Pi).
Estimate (static reading, nothing built): about the size of GK31..GK33, 6-10 test builds; small cost on the unit.
- Tap: every block sits in the slot wrapper composite `0x600006` (16 per DSP); its 0x80 members copy the block's
  input before member 5 (the model placeholder `0x600015`). Swap one 0x80 member's type for "stock copy + write to a
  free bus when this slot is tapped" (the ListenOut type-swap trick: no DM change; ~20-30 instructions, <1% load).
- USB 8: type swap at the USB 8 output member (DSP1 214..225, `0x6001c8` = USB 7/8 re-amp selector); switched by a
  new Re-amp Src (ID 161) value "Block In" or its own setting.
- Unknowns: (1) a per-slot tap on/off parameter on the wrapper's members that ARM can set; (2) where ARM sees the
  block selection change (event hook, never the UI tick); (3) DSP0 -> DSP1: room on the link or share Listen's feed
  (first version could be path 2 / DSP1 only).
- Needs DSP PM and ARM cave space: after (or with) the code-space build.
