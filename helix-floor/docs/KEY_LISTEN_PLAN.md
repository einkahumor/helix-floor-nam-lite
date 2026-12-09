# Key Listen: plan and research (test 1 passed on the unit in GK14, 2026-11-24)

Status: **research.** DSP side for the first test build done 2026-11-24 (section "DSP research results");
still open: the Global Setting, the save guard, the Tuner's mute (needed for Multi only).

## Spec (user, 2026-11-23)

The point: **it must be impossible to put Key Listen on a live output by accident.**

- On the keyed blocks (Hard Gate first): a **Key Listen** knob, Off / On. Off is the default.
- A new **Global Setting**, "Key Listen Output" (name to be decided), two values:

| Value | Main outputs (1/4", XLR, Digital) | Headphones |
|---|---|---|
| **Phones Only** (default) | unaffected: the normal signal keeps playing | everything else muted, USB playback and Return 3/4 included: only the listen signal |
| **Multi** | muted like the Tuner mutes them; the listen signal instead, so only the key is heard on whatever output is in use. **FX Sends not muted** | follows the outputs, as Multi always does |

- No per-block choice of where the listen goes (rejected by the user: Off/Phones/Out on the block makes a
  live accident possible).
- **Multi is for soundcheck or rehearsal with wireless IEMs from the monitor mixer** (nothing on the Phones
  jack). On a gig it should be avoided: there the mixer channel would have to be muted and PFL'd.
- **Hard requirement (2026-11-22), unchanged:** a preset must never be saved with Key Listen on. Until the
  ARM save guard exists, any Listen build is a test build only.

Answers (user, 2026-11-23):
- **Phones Only mutes everything else in the headphones, USB playback included.** Reason: while adjusting
  the key filters, no other signal should mask the changes. (Earlier the user said the listen signal
  would blend with Return 3/4; settled below: Return 3/4 goes silent too.)
- **Multi does not mute the FX Sends.** Reason: a Self-keyed gate or compressor after a Send/Return loop
  through external gear must keep hearing that gear. The design's Multi switches sit on the output sections
  after the paths, so the sends and the loop keep running anyway.

- **Return 3/4 is muted too** during Phones Only listening (user, 2026-11-23): only the key in the headphones.

## What is known already (HEADPHONES.md, PHONES_MENU_PLAN.md, scans of build 9)

- **Every output is made on DSP1** (`0x600001`): the 1/4", XLR and Digital sections each read their output
  bus, then (Headphones Monitor) add into **headphone bus 10**; members 238..242 read bus 10 and drive
  Headphone_Out. Return 3/4 joins bus 10 at member 201, **after every mute in both graphs**, which is why
  it survives the Tuner. A Phones Only listen feed joins at the same place.
- Path 1 runs on DSP0, path 2 on DSP1. DSP0's results reach DSP1 over link port 0 (LinkPort_Send `0x232a`
  / Receive `0x232b`, init 1 = channel). (Link port 1 is never touched.)
- **Link channels:** DSP0 sends 0..43. **Channels 2, 3 and 32 are sent but received nowhere** (no
  composite). 2/3 carry DSP0's copy of stereo bus 1; nothing on DSP1 reads stereo bus 1 (only path-output
  composite `0x60000b` can write it). Candidate to reuse for the listen feed (key + flag) from DSP0 to DSP1,
  once confirmed that bus 1 is not an Output-block destination on the Floor. Channel 32: which input it
  carries, still to check.
- **Mono buses 9, 10, 11 are unused** in every composite (the bus code accepts 0..11; the DI key uses 8).
- DSP1's graph memory is nearly full (test 2: DM 19,179 of 19,213; PM 8,638 of 8,638). New members
  must fit (bus members are DM 1, PM 0), or the heaps be grown (stage_slots2 sized them).
- Builds 6 to 9 proved custom on-chip primitives work (registry row -> our code); the simulator checks them.

## Design sketch

1. **Block side** (Hard Gate): a new member, enabled by the Key Listen knob, running a small custom
   primitive "ListenWrite": add the key into mono bus 9 and mark mono bus 10 (a full block of 1.0, the
   "listening" flag). Several listening gates just add up.
2. **DSP0 -> DSP1:** DSP0's system graph reads buses 9/10 and sends them on link channels 2/3 instead of
   the unused stereo bus 1 copy. DSP1 receives 2/3 and adds its own buses 9/10 (path 2 gates).
3. **DSP1, "ListenSwitch"** (custom primitive): where the flag is set, replace the signal with the key.
   - Phones Only: one switch on bus 10, **after** the Return 3/4 write (member 201) and before the
     headphone group reads bus 10 (member 238), so USB playback and Return 3/4 are replaced too.
   - Multi: switches on the output sections (after each reads its output bus, before the Global EQ), so
     every output, and the headphones following them, carry only the key.
   - The Global Setting picks which switches run (enables via DSP1 root ports, as Headphones Monitor does).
   Done on the DSP, the mute follows the knob within one block (0.33 ms), and needs no ARM change to the
   Tuner's mute logic.
4. **Global Setting** (ARM): a new item in Global Settings > Ins/Outs. Needs research (below).
5. **Save guard** (ARM): its own research, before any Listen build leaves test status.

## Research still to do

1. **Done 2026-11-24** (above). Confirm stereo bus 1 / link channels 2, 3 can't carry anything on the Floor (Output block destination
   list -> path output buses; `0x60000b`'s enables). Check what channel 32 is.
2. How a Global Settings item is made: setting IDs (the I/O store, `0x96..0xa4`, 15 IDs, table size),
   persistence, the menu page's item list and labels, the value formatter (`0x280941c8`), the boot fill
   from the model database (`0x28150f48`), and how a change reaches DSP1 (IDs 156, 158..161 re-send the
   DSP1 graph parameters). Is there a spare ID or an unused item on the Floor?
3. The Tuner's own mute. **Likely `muteOutput`, so the Tuner leaves the FX Sends running** (graph
   evidence, ARM not traced): DSP0's `muteOutput` drives both path-output mutes (60, 80) *and* enables the
   tuner's own output member 23, a pairing that only fits a tuner mute. It mutes at the end of each path;
   FX Send blocks sit inside the paths, before it. (`mute`, the other one, mutes the path inputs and would
   silence the sends.) The ARM side (handle table `0x2811d168`, entries 87 `mute` / 88 `muteOutput`, a
   generic handle-building loop at `0x28119f70`) wasn't traced. **Unit test that settles it:** a patch
   cable from Send 1 to Return 3, Headphones Monitor = "Return 3/4", an FX Send block on Send 1 in path 1,
   Tuner on: guitar heard = the Tuner doesn't mute the sends.
4. **Done 2026-11-24:** DSP1 has 31 DM spare, 0 PM; test 1 needs DM +3. DSP1 memory room for the new members; grow the heaps if needed.
5. Designed 2026-11-24 (ListenWrite, ListenRead, above); code and simulator tests come with the build.
6. The save guard: the preset save path and where block and snapshot values live when it serializes.

## DSP research results (2026-11-24, on GK11; tool: `analysis/busmap.py`)

**Buses.** Mono and stereo buses are separate sets of 12 each (mono 16 words each at `0xe7012`, limit
`DM(0xe3f4d)` = 12; stereo 32 words each, L/R interleaved, at `0xe70d2`, limit `DM(0xe3f4e)`; the boot clear
covers all 12 of each). Reads copy and zero the bus, writes add. In use on GK11: mono 0..8, stereo 0..10
(the headphone mix is **stereo** bus 10). **Free on both DSPs: mono 9, 10, 11 and stereo 11.**

**DSP0 -> DSP1.** Link channels **2, 3 and 32 are sent by DSP0 and received nowhere**. 2/3 carry DSP0's
stereo bus 1 (member 85 reads it, 86/87 send L/R). Stereo bus 1 is written only by the path Output block
(`HD2_AppDSPFlowOutput`, member 15 of 13 destination writes, chosen by its hidden `select` 0..12) and read by
nothing on DSP1 even in stock, so whatever that destination is, its audio already goes nowhere. Stock DSP1
also leaves its stereo bus 1 unread, so an unread bus is tolerated.

**Memory.** Heaps = the larger graph per kind: DM 19,212 (DSP0), PM 8,638 (DSP1). DSP1 has **31 DM spare,
0 PM**; DSP0 has 0 DM. Bus and link members are DM 1, PM 0; our primitives can be declared the same way.

**Headphones (DSP1).** Output sections add USB playback (`0x23a1`) before writing stereo bus 10, and Return
3/4 is added at member 201; member **238** is the single reader of bus 10 (then gains 239/240, Headphone_Out
241/242). So replacing bus 10's content at 238 replaces everything in the phones (outputs, USB playback,
Return 3/4) and nothing else. Members 230..237 (`0x60000c`) are the 8 parameter modulators, addressed by the
DSP1 map: not spare.

### First test build design (Phones Only, path 1, no Global Setting)

| Where | Change | Cost |
|---|---|---|
| Hard Gate Mono | knob **Key Listen** Off/On (slot 9, default Off) enabling a new member **ListenWrite** (custom): adds (key, 1.0) into **stereo bus 11**. The key is buffer 1 after Low/High Cut, exactly what the detector hears | tree/sub +1 (word 23 + `member_table()`), gate DM +1 |
| DSP0 system graph | member 85: stereo read bus **1 -> 11** (init value only); 86/87 then send (key, flag) on links 2/3 | none |
| DSP1 system graph | member 238: stock stereo read -> **ListenRead** (custom): the stock read of bus 10, then read and zero bus 11; where the flag is >= 0.5, both headphone channels = the key | none |
| DSP1 system graph | appended 245..247: receive links 2, 3 -> stereo write bus 11 (as build 3 appended 243/244) | DM +3 of 31 |

- Several listening gates add up: key = their sum, flag = their count (threshold 0.5).
- Listen off = bus 11 stays zero = member 238 behaves as stock. Mains, sends and USB outs are not touched
  at all in this build (only the headphone read changes), which is the Phones Only guarantee.
- DSP0's listen arrives one 16-sample period later on DSP1 (0.33 ms).
- Path 2 gates (DSP1) write bus 11 on DSP1 directly, so path 2 works with the same pieces; test it as
  step 2 of the build order, or in the same build if the first one is solid.
- Two custom primitives on unused registry ids, built and simulator-tested like build 6's Peek/Overwrite.
- Rides along: Key value "DI" -> "Guitar" (own flag).
- Known limits of test 1: a hard switch, so a click when Listen toggles (crossfade later). With the Tuner on,
  Listen still works (the gate sits before the path-end mute).
- **Saving:** in this build a preset saved with Listen on only reroutes the headphones, never a main output
  (no Multi yet). The save guard becomes a must before Multi exists; test 1 stays test-only regardless.

**Built 2026-11-24 as test build 13 (GK13, `--key-listen --key-label`, docs/KEY_LISTEN_TEST13.md).** The DSP code
went into stock primitives 0x20f / 0x105 / 0x104's unused code (ISA 0x8ea06..0x8ea66); the kernel's free regions were full.
Path 2 needs nothing extra (its gates write bus 11 on DSP1), so test 13 covers both paths.

## Build order (after the key filters pass)

1. Listen as a simple test: Key Listen On sends the key into the headphones only (Phones Only behaviour,
   path 1), no Global Setting yet (fixed to Phones Only). Test build only. **Done: GK14 passed 2026-11-24.**
2. Path 2 (DSP1 gates). **Done: covered by GK14.** Several listening blocks add up (confirmed on GK15, 2026-11-24, with differently filtered keys).
3. The save guard (order agreed 2026-11-24: before the Global Setting); then Listen stops being test-only. Research: [KEY_LISTEN_SAVE_GUARD.md](KEY_LISTEN_SAVE_GUARD.md).
4. **One listener at a time** (owner, 2026-11-24): turning Key Listen On in a block turns it Off in every
   other block, so listen signals never sum (the DSP sum stays only as a fallback). Listen stays on while other
   blocks are selected (so a Key Self listen can be followed while blocks earlier in the chain are adjusted).
   Rejected: turning Listen Off when another block is selected (breaks that Key Self use); may come back for
   Multi only.
5. **"Clear Listen"** (renamed from "Clear All Listen" 2026-11-28; research: [KEY_LISTEN_CLEAR.md](KEY_LISTEN_CLEAR.md)) in the Action menu (next to Save as User Default, Favorites, Clear All Blocks...):
   turns Key Listen Off in every block of the preset, whichever block is selected, so there is no hunting
   through gates (and later compressors) for the one listening. Also clears presets that still load with
   several On (saved by GK14, no load guard). Research for 4 and 5: the knob-setting call (so the DSP and
   the screen both follow), the moment Key Listen is set, and the Action menu's item table.
6. **Listen shows on the block** (owner, 2026-11-24; nice-to-have, not a priority). Colours are out (blocks are
   already coloured by category; recolouring dynamics blocks would confuse). Wanted look:
   - the listening block: its own icon darkened the way a bypassed block is, with a **headphones icon** on top;
   - every other block: dimmed (less than bypass, so bypassed blocks still stand out) with a **dim headphones**
     icon on top, so the whole grid says "something is listening".
   Needs a custom image: hxtra adds images to the image store (Entries 7 / 8: `hxtra/tools/image_store.py`,
   `add_item`, docs in `hxtra/docs/architecture.md`; written for the Stomp, check the Floor's layout). First check
   whether stock already has a headphones image (`hxtra/tools/icon_library.py` lists them). Research: the grid's
   block-draw routine (where it reads the enabled flag to darken), drawing one image over another, a dim level
   between normal and bypass, and the redraw when Listen changes. Unit screen only: HX Edit is out of scope
   (owner: a custom editor is being written for this project).
7. The Global Setting and Multi. The assignments guard had to land before this (GK25, 2026-11-28: a snapshot
   recall turned Listen On). **Done: GK26 (hook S) PASSED 2026-11-28**: snapshots, footswitch and EXP assignments
   can't turn Listen On; only the edit screen knob can (KEY_LISTEN_ASSIGN.md).

## Nice to have (not scheduled)

- **Eraser picture on Clear Listen** (owner, 2026-11-29; parked 2026-12-01): the Action panel's Clear Listen
  button uses the eraser icon of Clear Block / Clear All Blocks instead of text. Needs a new picture (repoint an
  unused image record); stock images in the scratch `img/` folder of the GK29 session (Button_Clear*.png).
- Listen shows on the block (step 6 above). The recurring "Key Listen On" message (GK30, passed) covers the need
  for now.

Scope (owner, 2026-11-28): Key / sidechain is planned for every dynamics block, mono and stereo, except the Legacy
blocks. Every Listen guard and feature (save, load, paste, user default, exclusive, Clear Listen) must cover all of
them: one shared table of (preset id, Listen index) used by every hook (KEY_LISTEN_CLEAR.md).

## Rides along with the first Listen build: the Key value "DI" becomes "Guitar" (owner, 2026-11-24)

The DI key reads only the Guitar In jack (not Aux, Mic, Variax, digital or USB), so "DI" misleads.
Display name only (the stored value stays 1, presets unchanged); check the knob value's character limit
first. Own flag so a bisect can drop it. If the next build turns out not to be a Listen build, the rename
waits rather than getting a flash of its own; until then the value stays "DI".
Later (research): a Key value that follows the path's Input block (Multi, Mic, Aux, Variax, digital), named
"Clean Input" or "Dry Input"; until then "Guitar" names the jack, as Line 6 does.
