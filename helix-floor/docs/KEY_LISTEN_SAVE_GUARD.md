# Key Listen save guard: research (2026-11-24)

Requirement (owner): a preset must never be saved with Key Listen on. Until the guard exists, every Listen
build is a test build. Research only so far: nothing built. Stock 3.80.0 addresses (Entry 0, ARM Thumb).

## Where things are saved

Presets are MessagePack ("l6-helix" blobs, the format `hxtra/tools/hx_ctl.py` decodes). Source file names
in Entry 0 name the modules: `presetSerializer.c`, `signalFlowPack.c`, `signalFlowUnpack.c`,
`hd_PresetManagement.c`, `controllersModelSerializer.c`, `snapshotModel.c`.

A block in a preset: `{24: {23, 25: preset id, 26: cab}, 9: kind, 10: enabled, 11: {2: n, 3: n, 4: [values]}, 12: {...}}`.
`11.4` is the knob values in slot order, **index 0 = slot 1** (checked on all 5 Hard Gate Mono blocks in the
307 factory presets, Entry 11: 5 values, Open..Level). Hard Gate Mono = **preset id 122** (Table 1 row, name
index 214, unique). **Key Listen (slot 9) = value index 8**, an int (type 2), Off = 0.

The save chain (both front panel and HX Edit), every link checked in the disassembly:

| Step | Address | What |
|---|---|---|
| preset serializer | `0x280fdc74` / `0x280fdb94` | clears a scratch buffer `0x281dd46c` (0x16a9 B), has HelixCore fill it with the path (`0x28137fd8`), packs it |
| callers | `0x28106af4` (packs into an rJFS file stream: preset storage), `0x280f3a98` (HX Edit editor service) | |
| flow packer | `0x28101560` -> grid entry `0x28100940` -> block body `0x280fff68` | |
| knob values | `0x280ffff4: bl 0x280ff414` with r1 = body + 0x0b | body+1..4 = preset id (u32, unaligned); body+0x0b = n; value i at body+0x0d+5i: type byte (1 bool, 2 int, 3 float) + 4 bytes |

The packer works on HelixCore's **copy** in the scratch buffer, not on the live preset: changing the copy
changes what is written, never the sound.

**Model user default** ("Model settings saved as user default!", `0x280b055a`): `0x281384b0` fills a 0x122-byte
copy of the block (the same body layout at +5, through `0x2814019c` -> `0x2813f9ec`), then `0x2814b488`
stores it. A default saved with Listen On would make **every new Hard Gate start with Listen On**: this path
needs the guard too. (`0x281384b0` has 3 more callers, probably block copy / compare: a guard there only
turns Listen Off in the copy, the safe direction.)

**Favorites** (owner, 2026-11-24: a block saved as a Favorite must not keep Listen On): `favoritesModel.c`
saves a block through the same copy, `0x280b1d30: bl 0x281384b0` into `0x2819838c`, then stores it
(`0x280b1c00`); `0x280b2648` (also called by the HX Edit service at `0x280f2666`, `0x280f39b4`) uses it too. So one
check after the copy in `0x281384b0` covers **user defaults and Favorites** (and anything else copying a block).

**Would a load guard alone do?** No. It covers presets (stored, imported, saved by GK14), but:
- Favorites and user defaults come back through the block copy when a block is inserted, not through the
  preset unpacker;
- snapshot values and controllers set the knob live after the load (a snapshot recall turns Listen On);
- the stored files would still hold On (an older Listen build loads them On).
A load guard is a good backstop for presets that come from elsewhere, not a replacement.

**Controller and snapshot assignments** are stored apart from the block: preset key 4 (per block position:
`{0: value index, 1: {0: controller, 2: min, 3: max, 6: {29: slot}, ...}}`, controller 19 = snapshot) and
key 10 (8 snapshots, each `2: [[flag, slot, raw value], ...]`). Values and min / max are **raw** (0.33,
True, 2), not 0..1. So a Key Listen assigned to a footswitch or to snapshots can be saved with an On
value there even when the knob itself is saved Off. There is no "not assignable" flag in the model DB
(all param meta keys listed: none).

**Load side** (HX Edit uploads, imported presets, presets saved by older builds): `signalFlowUnpack`, block
body `0x28100064` (key 11 -> `0x280ff518`). Not needed for the requirement, but a load guard there would
make the stored value irrelevant.

## Proposed guard, in builds (one hook each)

1. **Preset save** (the requirement's core): `0x280ffff4: bl 0x280ff414` -> `bl CAVE`. CAVE: if body
   preset id == 122 and n >= 9, zero value 8's 4 bytes in the scratch copy; then `b.w 0x280ff414`.
   About 30 bytes in the seg0 cave, 4 bytes at the site (stock bytes checked). Covers front-panel save, HX Edit
   save and every other msgpack write. Side effect: HX Edit reading the edit buffer sees Off
   (HX Edit doesn't know the knob anyway); anything that packs and unpacks internally turns Listen Off (safe).
2. **User default and Favorites**: the same check on the 0x122 copy in `0x281384b0` after `0x2814019c` (body at +5). Same check routine as 1, so 1 and 2 could share one build.
3. **Assignments**: either refuse assigning Key Listen (find the assign path: front panel and HX Edit), or
   at save write min = max = 0 and the snapshot values of its slot = 0. To research; until then: **don't assign
   Key Listen to a controller or snapshots**.
4. (Optional) **load guard** in the unpacker.

Test method (no RAM run on the Floor): the Thumb interpreter that tests `arm_guards.py` runs each hook against
made-up bodies (Hard Gate with Listen On / Off, other models, n < 9, other preset ids); on the unit: save with
Listen On, reload: Listen Off; HX Edit save the same.

## Side question from GK14: several listening blocks

On the unit only the first listening block is heard. The DSP code adds the keys (simulator: two gates sum).
With two Hard Gates both keyed Guitar and the same filters, the sum is the same guitar 6 dB louder, which
sounds like one block. Check on the next build: gate A High Cut low (dull), gate B Low Cut high (thin), both
Listen On, then A's Listen Off: does B's thin sound remain? Owner is fine with one block either way.
**Answered on GK15 (2026-11-24): the listen signals of several blocks are added together**, as designed.
