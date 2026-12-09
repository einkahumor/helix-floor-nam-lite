# Headphones Monitor on the Helix Floor 3.80.0 (research notes)

Goal: add "Return 1/2" / "Return 3/4" (optionally "1/4 + Return 3/4") to Global Settings > Ins/Outs >
Headphones Monitor, audible while the tuner is on. Static analysis of the stock file only; nothing
here has been patched or run on the unit.

All Entry 0 addresses are run-time addresses in seg2 (SDRAM, `0x28000000` = file offset `0x148d0`
of the word-swapped Entry 0). The NAM build grows seg0 only, so these addresses hold in both stock
and NAM builds.

## The setting

| | Value |
|---|---|
| Setting ID | **158 (0x9e)**, in the I/O store (IDs 0x96..0xa4) |
| Model DB param (Entry 4) | `phonesSelect`, model `HD2_AppDSP1` (model id 1, blob 2), slot **44**, type 2 (int) |
| Range | **min 1, max 3, default 1**: 1 Multi, 2 1/4", 3 XLR (int min/max/default in the 32-byte param record; meta `displayType list`) |
| Menu value names | `0x280999f4`: 20-byte slots `Multi` (slot 0, unused), `Multi`, `1/4"`, `XLR` |
| Menu label | "Headphones\nMonitor" at `0x28095e28` (27-byte label table) |

The stock Floor has **three** Headphones Monitor options, not five. The five-option list
(Multi, 1/4"+XLR, 1/4", XLR, Digital) is **ID 156 `masterVolSelect` = Volume Knob Controls**.
**Confirmed on the unit** (tonepush `captures/mac-globals-capture.log`, 2026-11-15, stock 3.80.0):
changing the settings on the Floor's own screen makes the unit send HX Edit an `ev22` notification
`{82:0, 68:9, 121:25, 106:{118:<id>, 119:<value>}}`:

| Change on the unit | id (118) | value (119) |
|---|---|---|
| Headphones Monitor Multi / 1/4" / XLR | 158 | 1 / 2 / 3 |
| Volume Knob Controls Multi / 1/4"+XLR / 1/4" / XLR / Digital | 156 | 1 / 2 / 3 / 4 / 5 |

HX Edit shows no Device Settings for the Floor, so these can only be changed on the unit.

ID 0x96..0xa4 -> DB param key list: `0x28151790` (15 x i32 string indices; -1 = none), DB selector
bytes `0x28151780`. Neighbours: 156 masterVolSelect, 157 masterVolume, 159 usbOutSelect,
160/161 usb6/7ReampSelect, 164 spdifOutVolume.

## Code (Entry 0)

| Address | What |
|---|---|
| `0x28150828` | settings get (r0 ID, r1 out record {u8 type, u32 value}); range check `cmp.w r0,#0x17e` |
| `0x28150914` | settings set (context, r1 ID, ...) |
| `0x2814f448` | I/O store write (r0 ctx, r1 ID, r2 record, r3 how) |
| `0x2814f2a8` | I/O store current-value read; table `0x284e66fc` (RAM, 0x2c per ID from 0x96) |
| `0x28150be8` | limits read: 0x20 bytes at record + 0x0c |
| `0x28150f48` | boot fill of the I/O table from the model DB (called from settings init `0x28151320`) |
| `0x280941c8` | value -> text formatter, `tbh` on the ID at `0x280941e8`; case 158 at `0x28094fec`, case 156 at `0x28095208` (`list + value*20`, copied by `0x281564a4`) |
| `0x2814f9ea` | in the write: IDs 156 and 158..161 call `0x28137e48(0, 1)` -> `0x2813df74`: re-send the path graph to the DSP |

So a change of Headphones Monitor is applied by re-sending `HD2_AppDSP1`'s parameter, not by a
hardware register.

## DSP side: what the value controls

Member numbers below are 0-based indices into the composite's member table. The parameter map
names its target by a blob word offset `p`, and the member is `blob[p + 1] - 1` (the same rule as the
per-member init records). `p = 13` is the root composite itself: those writes set the composite's
own parameter ports, which reach members through the members' connection records (conn word `a`
-> root port `a // 2`). A port bound this way acts as the member's **enable**: a disabled member
does not run.

How the graphs read: a composite is a flat list of members run in order. Each member reads and
writes numbered buffers (a small register file that is reused), so the order of members matters.
Every I/O primitive carries its number as init parameter 1 in its Blob 0 member record.

### Primitive names (Entry 6 audio-block database, same order as its records)

| Primitive | Name |
|---|---|
| `0x2a94` / `0x2a95` / `0x2a96` / `0x2a97` | Guitar_In / Aux_In / Mic_In / **FX_Return_In** |
| `0x232a` / `0x232b` | **LinkPort_Send / LinkPort_Receive** (DSP0 -> DSP1), init 1 = link channel |
| `0x2aa8` / `0x2aa9` / `0x2aaa` / `0x2aab` | Unbalanced (1/4") out / XLR out / FX_Send_Out / **Headphone_Out** |
| `0x261a` / `0x2618`, `0x25e8` / `0x25e6` | stereo / mono bus read, stereo / mono bus write (init 1 = bus number; writes to one bus add up) |
| `0x225` Linear_Gain, `0x80` Gain (dB), `0x84` 2-input mixer (dB per input), `0x2391` Sum, `0x251f` Sum_3x1, `0x238f` CPU_Load | |
| `0x60000a` | stereo mute (two `0x2338` ramps; pid 1 on/off, pid 2 ramp 7.5 ms) |

### FX returns over the link

| Return (FX_Return_In index) | DSP0 member | Link channel | Sent from DSP0 |
|---|---|---|---|
| 1 (idx 0) | 6 | **24** | member 158, **before** mute 9 |
| 2 (idx 1) | 7 | **25** | member 8, before mute 9 |
| 3 (idx 2) | 13 | **26** | member 156, before mute 16 |
| 4 (idx 3) | 14 | **27** | member 15, before mute 16 |

Index 0..3 = Return 1..4 is inferred from the order and from the path-input selector pairing
24/25 and 26/27 as stereo pairs; confirm on the unit. DSP1 already receives these channels at
members 53/54 and 58/59 (then DSP1 mutes 55/60, then the path-input buses) and inside both
path-input selectors (`0x6001c7`). A channel can be received more than once.

Other link channels from DSP0: 0..19 = ten stereo bus copies (members 82..111), 20..23, 28..43
= the other hardware inputs.

### DSP1: `HD2_AppDSP1`, composite `0x600001` (238 members): the outputs

| Members | What |
|---|---|
| 3..18 | the 16 block slots of the path running on DSP1 (`0x600006`) |
| 21..59 | link receives -> path-input buses (53/54, 58/59 = returns, through mutes 55, 60) |
| 63, 76 (`0x6001c7`) -> 64, 77 | the two path-input selectors (19 receives each), through mute |
| 97 -> 98, 117 -> 118 | path outputs: mute, then `0x60000b` writes the output buses 0..9 |
| 123..144 | **1/4" out**: read bus 2 -> Global EQ (`0x60001d`) -> Apply-EQ crossfades **127, 133** -> **write bus 10 (138, port 36)** -> volume gains 139/140 -> `0x2aa8` |
| 145..166 | **XLR out**: read bus 3 -> EQ -> crossfades **149, 155** -> **write bus 10 (160, port 39)** -> gains -> `0x2aa9` |
| 167..196 | digital outs (`0x2aae`, `0x2aad`) from buses 4, 5, each **writing bus 10 (177, 192, port 42)** |
| **197..201** | **read bus 10 -> gains 198/199 (`headphoneFollowsMaster`, port 45) -> Headphone_Out `0x2aab`** |
| 202..213 | FX Send outs (`0x2aaa` x4) |
| 119..122 | **USB In 1/2 direct playback**: receive ch 36/37 -> `0x23a2` writes root port 1 (L) / 2 (R); every output region adds them back with `0x23a1` (r19 = port). **Not spare** (the first test build overwrote them, see PHONES_RET34_TEST.md) |
| 214..225 | USB outs (`0x2aac` x8; `0x6001c8` = the USB 7/8 reamp selector) |

**Headphones Monitor** (`phonesSelect`, slot 44) only switches root ports, i.e. which output
regions add into bus 10:

| Value | Ports on | Headphones hear |
|---|---|---|
| 1 Multi | 36, 39, 42 (+45) | 1/4" + XLR + digital |
| 2 1/4" | 36 | the 1/4" region (138) |
| 3 XLR | 39 | the XLR region (160) |

(Ports 36/39 are `value == 1 or 2` / `value == 1 or 3`, op 88 logic nodes.)

Correction to earlier notes: members 127/133/149/155 (`0x84`) are the **Apply EQ** crossfades
(dry vs Global-EQ'd), driven by `applyEQ`/`enableGlobalEQ`/`masterVolSelect`, not by Headphones
Monitor.

Other DSP1 parameters: `mute` (slot 38) -> 55, 60, 64, 77 (input side); `muteOutput` (slot 49) ->
97, 117 (path outputs); `masterVolume` -> 139/140, 161/162, 178/180, 193/195, 198/199.

### DSP0: `HD2_AppDSP0`, composite `0x600000` (194 members): inputs and tuner

| Members | What |
|---|---|
| 0 -> **3** | path input A (`0x600002`), mute |
| 4 (`0x600011`) -> **5** -> 23 (`0x600013`) | tuner input selector -> mute -> tuner output (`tunerInputSelect` -> 4, `tunerOutputSelect` and `muteOutput` -> 23) |
| 6, 7, 13, 14 | FX returns (table above); **9**, **16** mute the copies that go to the path-input buses |
| 20 -> 21 -> 22 | Mic_In -> `micLowCut` |
| 24 -> **27** -> 28..59 -> **60** -> 61 | path input B -> mute -> path -> mute -> output (`outputSelect.1` -> 61) |
| 62..79 -> **80** -> 81 | second output (`outputSelect.0` -> 81) |
| 82..154, 184/185 | other inputs read and sent over the link |
| 159..162 | the tuner: sum -> 2 filters -> `0x271d` (440 Hz reference) |
| 163..183 | the 16 block slots of the path running on DSP0 |

DSP0 `mute` (slot 38) -> 3, 9, 16, 27; DSP0 `muteOutput` (slot 44) -> 60, 80 and the tuner output 23.

### Tuner (ARM side)

`appDspTuner.c` (functions `0x281263a8`..`0x281266ec`) looks up only DSP0's `tunerInputSelect`,
`tunerOutputSelect` and `tunerEnable` (string ids 4186/4187/4182, table `0x28126a54`) plus the
tuner model's `Reference`. `tunerEnable` writes no graph member. Whatever mutes the outputs for
the tuner sets `mute`/`muteOutput` from elsewhere (handle table `0x2811d168`: `mute` entry 87,
`muteOutput` 88; loaded near `0x28119f70`). Not traced; the design below does not depend on it.

## Design for "Return 3/4" / "Return 1/2"

Every mute in both graphs (DSP0 3/5/9/16/27/60/80, DSP1 55/60/64/77/97/117) is upstream of the
link sends of the raw returns or upstream of bus 10. So a return received on DSP1 and added into
bus 10 **before member 197** stays audible whichever mute the tuner uses.

New members in `0x600001`, inserted before member 197 (buffers 4/5 are free there):

| New member | Primitive | In / out | Init | Enable |
|---|---|---|---|---|
| R3 | `0x232b` LinkPort_Receive | -> b4 | ch 26 | new root port P |
| R4 | `0x232b` LinkPort_Receive | -> b5 | ch 27 | P |
| W | `0x25e8` stereo bus write | b4, b5 -> | bus 10 | P |

(Return 1/2: the same with channels 24/25 and port Q.) Then:

- pmap (blob 2): value 4 -> P only, value 5 -> Q only, value 6 ("1/4 + Return 3/4") -> 36 + P;
  values 1..3 unchanged. Raise `phonesSelect` max in Entry 4; names in a code cave; repoint the
  formatter literal for case 158.
- Inserting shifts every later member: all 1-based member references >= 198 in blob 2 (node tree,
  init list, post-init, pmap paths, sub-bind) and the composite header must move by +3. Must pass
  `sharc_blob0_check`, the simulator, and the guard tests.
- A smaller **first test build**: the three members with no enable binding (Return 3/4 always
  added to the headphones), and nothing else: no menu, no pmap, no ARM change. It proves the
  receive, the bus add and the tuner behaviour on the unit before the menu work.

## Open questions

1. Confirm FX_Return_In index 0..3 = Return 1..4 (test build: listen with a source on Return 3).
2. Whether a bus write needs anything else to join bus 10 (check the bus-write primitive on the
   SHARC side, or copy an existing writer's member record exactly, e.g. 138).
3. Composite header and port count: adding port P/Q may need the root's parameter-port count
   (header field 0 = 48) raised; the always-on test build avoids this.
