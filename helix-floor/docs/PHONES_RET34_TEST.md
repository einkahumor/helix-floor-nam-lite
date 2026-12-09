# Test build plan: Return 3/4 always in the headphones

## Result on the unit (2026-11-16): FAILED, do not keep installed

- NAM block works. Return 3 -> left, Return 4 -> right in the headphones (mapping confirmed).
- **Tuner on: the Return 3/4 feed stays audible** (the design's key requirement holds).
- Not tested: USB playback (expected broken by the defect below), FX Loop blocks on 3/4, DSP load.
- **Defect:** path 2's output is heard on the right in the headphones on every Headphones Monitor
  value (gone with path 2 input = None). Cause: members 119..122 are not spare. 119/121 receive
  USB In 1/2 (ch 36/37) and **120/122 (`0x23a2`) write them to the root's ports 1/2 (`r19` = port)**;
  every output region reads those back with `0x23a1` (r19 1/2) and adds them (USB playback goes
  to all outputs). This build removed the port-1 writer (USB In L lost) and left 122 reading b0 =
  path 2's output L, so path 2 L is added to the **right of every output** and USB In R is gone.
- Master Volume knob reported as doing nothing: not explained by this change; check Volume Knob
  Controls (left on Digital by the globals capture restore) and compare on the plain NAM2 build.

Next version must keep 119..122 and insert new members instead (see HEADPHONES.md).

Status: **flashed 2026-11-16** (the unit's first custom firmware; the Updater sat at "Gathering
Update Information" for a while before it started). Boots normally, Amp > NAM is listed. On-unit
checks below not yet done. Built 2026-11-15: `build_floor2.py <stock> --phones-ret34-test` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESRET34_TEST.hxf` (MD5 `207d635b8371cd5d57998674cce6651a`).
19 words changed in members 119..121; all build checks pass; without the flag the build is still
`d44f61687519f9557265658748ac828f` (checked by rebuilding, not yet by a pinned test).
Background in [HEADPHONES.md](HEADPHONES.md).

## Goal

Prove four things on the unit with the smallest possible change:

1. DSP1 can receive FX Return 3/4 over the link (channels 26/27) and add it into the headphone
   bus (bus 10).
2. Return 3 lands left and Return 4 lands right (FX_Return_In index 2/3 = Return 3/4).
3. The return stays audible while the tuner is on.
4. Nothing else changes (main outs, FX loops, USB, DSP load, presets).

No menu, no new Headphones Monitor value, no ARM code. The Headphones Monitor range stays 1..3,
so going back to stock firmware needs no settings change for this build.

## The change: three member records in Blob 0, nothing else

Composite `0x600001` (DSP1's system graph). Members 119..122 receive USB In 1/2 (link channels
36/37, after DSP0's `usbInGain0_1`) and feed two `0x23a2` sinks, most likely level meters. Nothing
in the model blob (tree, init lists, parameter map) refers to them. Buffers 4/5 are free there:
nothing reads them before members 125/126 write them.

Rewrite three of those records in place, so no member is renumbered:

| Member | Stock | Becomes | How (20-word record, offsets into existing Blob 0 lists only) |
|---|---|---|---|
| 119 | `0x232b` receive ch 36 -> b0 | `0x232b` receive **ch 26** -> **b4** | out list -> member 202's `[4]` (`0x3769`); init -> member 58's `(1, 26)` (`0x33b1`) |
| 120 | `0x23a2` meter of b0 | `0x232b` receive **ch 27** -> **b5** | copy of member 59's record; out list -> member 201's `[5]` (`0x3766`); dm 1, pm 0, word 19 = 0 |
| 121 | `0x232b` receive ch 37 -> b0 | `0x25e8` **write bus 10** from b4/b5, **no enable binding** | copy of member 177's record (in `[4,5]` at `0x36c2`, init `(1, 10)` at `0x36c4`) with word 1 = 0 (no connection record) |
| 122 | `0x23a2` meter of b0 | unchanged | (now meters b0 = the path output after mute 117; harmless) |

Words 0 and 5 of each record keep the member's own index (119/120/121). No list contents are
edited, only which existing list a record points to, so other members that share those lists
are untouched. The composite's DM need drops (the meter's 13 words become 1); its PM need is
unchanged.

Bus 10 is then: Return 3/4 (always) + whatever regions Headphones Monitor enables, read at
member 197, then the `headphoneFollowsMaster` gains, then Headphone_Out.

### Why not insert new members instead

Inserting before member 197 shifts members 197..237. Every 1-based reference to them in blob 2
(node tree, init and post-init lists, parameter-map paths) would have to move, and the member
table relocated. That is the right shape for the final feature, but it is much more to get wrong
for a first listen. Rewriting 119..121 changes 60 words and nothing else.

### What it costs

- DSP1 no longer receives USB In 1/2 at 119/121, and the two `0x23a2` sinks lose that source. If
  they are meters, a USB In 1/2 level indicator (if anything shows one) reads the path output
  instead. USB In 1/2 audio itself is unaffected: it still reaches the paths through the input
  selectors (`0x6001c7`) and the bus receives at 21..45.
- Return 3/4 is always in the headphones at unity, on every Headphones Monitor value. A loop that
  uses Return 3/4 for an FX loop will be heard twice (once dry from the return, once through the
  path). Expected for this test only.

## Code

New, in the repo (patch scripts only; no built files committed):

- `helix-floor/floor/stage_phones_ret34.py <in.l6ia> <out.l6ia>`:
  1. Find Blob 0 in Entry 5 (`blob0_tail`) and composite `0x600001` from the composite table.
  2. **Stock-bytes check** (hxtra practice): assert the exact 20 words of members 119, 120, 121,
     122, 58, 59, 177, 201, 202 and the list words at `0x3769`, `0x3766`, `0x33b1`, `0x33b4`,
     `0x36c2`, `0x36c4` equal the stock values printed above. Any mismatch stops the build.
  3. Write the three records. Assert only those 60 words differ from the input.
  4. `sharc_blob0_check` on the new Blob 0 (with the build's `BLOB0_CAP`).
  5. Re-parse `0x600001` and assert: 119 = `0x232b` out `[4]` init `(1,26)`; 120 = `0x232b` out
     `[5]` init `(1,27)`; 121 = `0x25e8` in `[4,5]` init `(1,10)`, no connections; every other member
     identical to stock.
  6. Rebuild the archive (`l6ia.rebuild_archive`, Entry 5 only).
- `build_floor2.py --phones-ret34-test`: runs the stage after `stage_main`, writes
  `build/Helix_Floor_v3.80.0_NAM2_PHONESRET34_TEST.hxf`. Without the flag the build is
  byte-identical to today's (MD5 `d44f6168…`, pinned in a test).
- `test_phones_ret34.py`: runs steps 2..5 against the stock file, and checks the flag-off MD5.

The full existing chain still runs on this build: `l6ia_verify` ALL OK, KernelCheck (SHARC
simulator), ARM guard tests, IR-title tests. Note: KernelCheck exercises the NAM kernel, not the
system graph, so it does not test this change; `sharc_blob0_check` and the decode test are the
checks for it.

Untouched: bootloader, Entry 0 (ARM), Entry 2 (SHARC code, heaps), link port configuration, DMA
channels.

## Risk

| | |
|---|---|
| ARM code | none changed |
| Bricking | low: the bootloader is untouched; a bad DSP graph shows up as no audio or a hang at the splash, not a dead unit |
| Most likely failure | no return in the headphones (e.g. if a bus write overwrites rather than adds, the later region writes replace it). Harmless |
| Worse failures | noise or a loud signal in the headphones if a buffer is wrong; DSP1 refusing the graph (silence or splash hang). **Start with the headphone level at minimum** |
| Recovery | hold footswitches 6 + 12 at power-on, Line 6 Updater in Offline Mode, stock 3.80.0 |

Overall: **low-to-medium**. It is the first change to a system graph on this unit; everything
else about it is small.

## On the unit (only after you approve the flash)

Before: quit HX Edit. No settings to change first.

1. Install with Line 6 Updater as usual. Headphones on, level at minimum.
2. Boots, presets load, guitar through the main outs as before.
3. A steady source (phone, synth) into **Return 3 only**: headphones, left side. Then Return 4:
   right side. If it is the other way round, or Return 1/2 is heard instead, the index mapping
   is off; note which.
4. Cycle Headphones Monitor Multi / 1/4" / XLR: the return is heard on all three.
5. Main 1/4" and XLR outs: the return is **not** there (unless a preset routes it).
6. Engage the tuner: the return **stays** in the headphones, the guitar mutes as usual.
7. A preset with an FX Loop block on Return 3/4, and USB playback from a computer (USB In 1/2):
   both still work.
8. Note the DSP load of a full preset (should match the NAM build).

Report what you hear; then the menu version (new Headphones Monitor values) is the next build.
