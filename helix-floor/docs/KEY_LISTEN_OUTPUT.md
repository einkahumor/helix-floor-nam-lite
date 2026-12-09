# Key Listen Output: the Global Setting (research, 2026-11-28)

Plan step 7 (KEY_LISTEN_PLAN.md). The owner, 2026-11-28: a global Listen Output with "Phones, Multi, XLR, 1/4",
Digital, something, not sure what we need". This note lists what the Floor can offer and what each costs.
Offline only; nothing built.

## The outputs (DSP1 system graph, `0x600001`; HEADPHONES.md)

Every output is made on DSP1, each section reading its own output bus:

| Output | Members | Reads | Notes |
|---|---|---|---|
| 1/4" (Main L/R unbalanced) | 123..144 | stereo bus 2 (read at **123**) | -> Global EQ -> writes the phones bus 10 (138) -> volume -> `0x2aa8` |
| XLR (Main L/R balanced) | 145..166 | stereo bus 3 (read at **145**) | -> EQ -> bus 10 (160) -> volume -> `0x2aa9` |
| Digital (S/PDIF / AES; whether L6 Link is fed from here: not checked) | 167..196 | stereo buses 4, 5 | each writes bus 10 (177, 192) |
| USB 1..8 | 214..225 | (path outputs) | `0x6001c8` = USB 7/8 reamp selector |
| FX Sends 1..4 | inside the paths / `0x2aaa` | | **never** (owner, 2026-11-23: Self-keyed blocks after a loop must keep hearing it) |
| Headphones | 238 (ListenRead since GK14) -> 239..242 | stereo bus 10 | the Phones Only switch today |

Headphones Monitor (stock 1..3 Multi / 1/4" / XLR, ours 4..7) chooses which sections add into bus 10, so in
any mode but Phones Only **the phones follow what they monitor**.

## Values worth offering

| Value | Listen replaces | Use | Safety |
|---|---|---|---|
| **Phones Only** (default) | headphones only (today's GK14 behaviour) | adjusting key filters at any time | never reaches a live output |
| **Multi** | 1/4", XLR, Digital (and so the phones) | soundcheck with IEMs from the monitor mixer | live outputs: only on purpose |
| **1/4"** | 1/4" only | a rig where the 1/4" outs feed monitors / IEM and the XLRs go front of house | |
| **XLR** | XLR only | the reverse | |
| **Digital** | S/PDIF / AES | digital IEM / mixer feed | |
| (USB) | not recommended: USB 1/2 is the recording / reamp path; nothing found that needs a listen there | | |

Suggested set: **Phones Only, Multi, 1/4", XLR, Digital**. That's the owner's list without the open
"something". A "1/4" + XLR" value (stock Volume Knob Controls has it) is cheap to add if wanted. Sends are never
offered.

## How (DSP), within the 245-member cap

DSP1 is at its 245-member cap, so no new members: the GK14 trick, again. Each section's **first member**
(the stock bus read at 123, 145, 167/182) gets a listen-aware read primitive: the stock read, then "if
listening and this output is selected, replace both channels with the key". Notes:
- **One reader per bus**: today ListenRead at 238 reads and zeroes bus 11 (the key + flag). With several
  switches, the first one in graph order (123) must read bus 11 once into a small DM scratch (key + flag,
  32 words) and every later switch (145, 167, 182, 238) uses the scratch. 238 keeps Phones Only.
- Which outputs switch: one DSP1 parameter for the Global Setting, fed the way Headphones Monitor is (the DSP1
  map writes root ports / member parameters; `stage_phones_menu.py` did this for values 4..7). The primitive reads
  a mode value: bit per output.
- Code: one primitive for all sections, in unused primitive code (`UNUSED_SHARC_PRIMS`; the kernel's free
  regions are full; ListenWrite / ListenRead took `0x20f / 0x105 / 0x104`). Simulator-tested like ListenRead.
- DSP1 DM: 28 words spare after GK14 (31 - 3), and a 32-word scratch doesn't fit in the spare heap. Put the
  scratch in the switch member's own memory instead, or grow the heap (stage_slots2 sized them): to check first.
- Replacing at the section's read means the key goes through Global EQ and the output volume, like the tuner's
  mute point. Clicks: crossfade (plan step 8) applies to every switch.

## How (ARM): the Global Setting item

Still open, as in KEY_LISTEN_PLAN.md research item 2: how a Global Settings item is made on the Floor (a spare
setting ID, persistence, the Ins/Outs page's item list and labels, the value formatter `0x280941c8`, the boot
fill `0x28150f48`, and how a change reaches DSP1: IDs 156, 158..161 re-send the DSP1 graph parameters).
HXtra's Stomp findings list free int setting IDs **63, 74, 78, 120, 132** (verified on the Stomp: values persist):
the same numbers have to be checked on the Floor. HX Unbound Floor's roadmap has "Settings pages (HXtra's
virtual settings are the model)" not started; a Listen Output item would be a good first user, worth doing in a
way they can take. Two ways:
1. **Our own item on Ins/Outs** (as the phones menu extended Headphones Monitor's list): smallest, Floor-only.
2. **A settings page engine** (HXtra's virtual settings ported): bigger, shared with HX Unbound Floor's plans.

## Safety

- Default Phones Only; any other value only by choosing it in Global Settings.
- A preset can never carry Listen On (GK20..GK25 guards), so Listen Output can only take effect while someone is
  deliberately listening.
- Optional, worth asking the owner: fall back to Phones Only at boot (don't persist Multi / 1/4" / XLR / Digital).

## ARM research (2026-12-01, stock 3.80.0, offline)

Owner, 2026-12-01: go ahead with Global Listen Output (values Phones Only, Multi, 1/4", XLR, Digital).

**The menu has room.** The Floor's Global Settings pages have **6 items** (one per knob): the page paint
(`0x280c24d0..0x280c25d0`) reads `table[page * 6 + slot]` (`[view + 0x42]` = page, `0x17e` or anything > `0xca` =
empty). Ins/Outs' table is at `0x280c3e2c` (literals `0x280c2d60`, `0x280c3538`, `0x280c3820`, `0x280c3d18`):
page 1 `{0x1f Guitar In Pad, 0x08 Mic 48V, 0x20 Mic In Gain, 0x96 Mic In Low Cut, 0x9f USB In 1/2 Destination,
0x99 USB In 1/2 Trim}`, page 2 `{0..5}` (1/4", XLR, Send/Return 1..4), page 3 `{0xa0, 0xa1 Re-amp Src, 0x9c Volume
Knob Controls, 0x9e Headphones Monitor, 0x06 Digital Output, 0xa4 Digital Out Level}`, page 4 `{0x07 Sample Rate,
five empty}`. So "Listen Output" can be **page 4, knob 2**: one halfword at `0x280c3e52` (`0x17e` -> the ID), no
table move. (Other tables: Displays `0x280c3e08`, Footswitches `0x280c3e14`.)

**A spare stored ID: 74 (`0x4a`).** Main store IDs 0..`0x88`; long labels 27 bytes each at `0x28097c58 + 27 * ID`
(literal `0x280940d4`, label function `0x28094020`). Empty labels: 21, 28, 29, 56..63, 74, 78, 85..93, 100, 101,
118..125, 129..132. ID 74: empty label, no direct get / set call in the program, stock limits an int with default 1
(limits function `0x2814ea2c`, tbh at `0x2814ea4a` on ID - 0x3f, case `0x2814f06a`), and the store write takes it as
a normal setting (case `0x2814f8e4`: stored, unsaved byte set, so the save worker writes it). The same ID on the HX
Stomp (hxtra) kept a value over a power-cycle and a stock-firmware boot. Because a unit already holds 1 there, the
values are **1 Phones Only (default), 2 Multi, 3 1/4", 4 XLR, 5 Digital**: a first boot reads Phones Only, and so
does anything out of range.

What ID 74 needs (GK31, the setting alone, no audio effect):
- label: write "Key Listen\nOutput" into its empty 27-byte slot (`0x28097c58 + 27 * 74`), in place;
- limits: no stock case gives 1..5, and the tbh can't reach the cave, so a hook at the limits function's entry
  (`0x2814ea2c`: `ldr r3,[r0,#4]; cmp.w r3,#0x17e` -> `b.w cave`): ID 74 -> int 1..5, default 1; else the two
  instructions and back to `0x2814ea36`;
- value names: the page paint draws the value with `0x28122d38(ctx, limits, value, out, 0x20, 1)` (`bl` at
  `0x280c2588`); with that last argument 1 it takes the model-database path, not the formatter `0x280941c0` (its
  case for 74 is the default number). Still to read: the single-slot repaint (`0x280c2f60..`, after a knob turn)
  and which call draws the text there; then own those `bl`s: ID 74 -> the names, else stock;
- page 4 knob 2: the halfword above.

**The I/O store** (IDs `0x96..0xa4`, 0x2c-byte records, write `0x2814f448`): each ID has a model-DB key
(`0x28151790`) and a selector (`0x28151780`, 0 = `HD2_AppDSP0`, 1 = `HD2_AppDSP1`):

| ID | Key | Sel | Label |
|---|---|---|---|
| 150 `0x96` | micLowCut | 0 | Mic In Low Cut |
| 151, 152 | auxSense, guitarSense | 0 | (none) |
| 153 `0x99` | usbInGain0_1 | 0 | USB In 1/2 Trim |
| 154, 155 | -1 (no DSP parameter) | 0 | |
| 156 `0x9c` | masterVolSelect | 1 | Volume Knob Controls |
| 157 `0x9d` | masterVolume | 1 | (the knob) |
| 158 `0x9e` | phonesSelect | 1 | Headphones Monitor |
| 159 `0x9f` | usbOutSelect | 1 | USB In 1/2 Destination |
| 160, 161 | usb6/7ReampSelect | 1 | Re-amp Src (USB 7 / 8) |
| 162, 163 | xlrSense, unbalSense | 1 | " " (hidden) |
| 164 `0xa4` | spdifOutVolume | 1 | Digital Out Level |

- Not spare: xlrSense / unbalSense (`HD2_AppDSP1` slots 62 / 63) drive DSP1 root ports 46 / 47 through the map
  (input nodes 119 / 120); 151 / 152 are the input jack senses.
- A change re-sends the DSP1 graph only for IDs 156 and 158..161 (`0x2814f9ea`: `cmp r5,#0x9c` / `sub r3,r5,#0x9e;
  cmp r3,#3`) through `0x28137e48(0, 1)` -> `0x2813df74` -> `0x2811d06c(core + 0x505c)`.
- The second store, IDs `0xbe..0xc9` (12 records), sends each value to its model by key through `0x281167bc(model
  ctx, ?, key, record)` (`0x2814f7e4`); the same call is the likely way to give `HD2_AppDSP1` a new parameter's value.

**Way forward (proposed).** The setting needs its own ID (label, limits, value names, persistence) and its value
must reach a new `HD2_AppDSP1` parameter (Entry 4 record + an input node in blob 2's map, as `--key-listen` added
KeyListen to the gate), whose map nodes switch the outputs' Listen bits. Owner, 2026-12-01: the value is **kept over a
power-cycle** (not reset to Phones Only at boot). Build order: GK31 the setting (ID 74, above; nothing reads it);
GK32 the value to DSP1 (new `HD2_AppDSP1` parameter, sent on a change and at boot, e.g. from hook K's 10 ms tick when
the value differs from the last one sent) and the output switches.

## Built (2026-12-02): GK32

Final shape (supersedes the page 4 / 1..5 / Multi notes above): GK31's setting on Ins/Outs page 3 knob 5, values
1 Phones, 2 1/4", 3 XLR, 4 Digital; GK32 routes it ([KEY_LISTEN_TEST32.md](KEY_LISTEN_TEST32.md)). Differences from
the plan above: no scratch memory (238 hands DSP0's key over in bus 11 for the next block instead); the selection
is per read (pid 2 of each ListenOut member, written by the map from `keyListenOutput`), not a bit mask; the value
reaches HD2_AppDSP1 through the stock model calls `0x28116710 / 0x2811672c / 0x28116734 / 0x281167d0 / 0x281167bc`
(the I/O store's own) from hook R, not through the store write.
