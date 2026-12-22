# I/O routing research: key sources, RTA tap, phones sources, Send/Return to USB / Digital (2026-12-14)

Offline only, on stock 3.80.0 (`build/floor2_stock.l6ia`). Nothing built, flashed or committed. Status labels:
**verified offline** (read from the stock code or data), **inferred** (follows from verified facts, not run),
**hypothesis** (needs a simulator run or a unit test).

Why: the owner's roadmap (2026-12-14) wants the Hard Gate key on many blocks with many sources (Guitar, Aux, Mic,
USB returns, Digital in, FX Loop returns, several blocks keyed from different sources in one preset), the selected
block's pre / post audio on USB 8 for an RTA in Fretwire, Headphones Monitor with USB in 7/8 (computer playback)
and Digital in, and Send / Return / FX Loop blocks routed to USB and Digital I/O. With buses (the GK3..GK6 way)
every new source costs a free bus and two DSP1 system-graph members, and DSP1 is at its 245-member cap in our
builds (238 stock + 5 phones menu + 2 Guitar key). This research looks for a way that costs no members.

## Result in one paragraph

DSP0 already sends **every input** to DSP1 over the DSP-to-DSP link, one 16-sample channel each, and the link
receive primitive is a plain, non-destructive copy whose channel **a parameter can change at run time**. So on
DSP1 (path 2) any block can hear any input with a **stock** receive member and a knob: no buses, no system-graph
members, any number of blocks, different sources at once. DSP0 (path 1) is the catch: its path graphs run
**before** most of the input sends, so a DSP0 block can't read this cycle's input from the link. A small custom
primitive ("InputTap") that reads the hardware input directly on DSP0 and the link on DSP1 solves it. The stock
boot code already stores which DSP it is (`DM(0xc7360)`), and InputTap (44 instructions in dead stock code)
matches the stock readers and receive bit for bit in the simulator (section 4a). The 245 cap's cause was not
found.

## 1. The link primitives (verified offline)

| Primitive | Registry row | Init / control | Process (ISA) | What it does |
|---|---|---|---|---|
| `0x232a` link send | `0x200340` | `0x611262` / `0x611246` | `0x8da1f` | if state (channel) <= 0x40: copy 16 samples from its input (I1) to `DM(0xc74d2) + 16 * ch` |
| `0x232b` link receive | `0x200348` | `0x611262` / `0x611246` | `0x8da35` | if channel <= 0x40: copy 16 samples from `DM(0xc74d3) + 16 * ch` to its output (I2) |

- One flat frame per direction: channel *n* at offset 16·n. Up to 64 channels (the check is `ch > 0x40`).
- A receive **doesn't change the frame**, unlike a bus read, which empties the bus. Stock already has several
  receivers on one channel (link 28..31, 33: DSP1's path-input selector and the USB 7/8 re-amp selector).
- **Control `0x611246`: pid 1 = the channel.** It toggles bit 0 of the pid (zero only for pid 1), truncates the
  float value and stores it in the state word. That's the same pid the init list `[1, ch]` sets. So a model blob
  writer to pid 1 of a receive member switches the channel while running.
- Each process call reads the frame pointer fresh, so if the pointers move each cycle (DMA rings, as on the Stomp:
  hxtra `docs/research/sharc/usb-routing.md`), a receive in a block reads exactly what stock receivers read. Who
  sets `0xc74d2/0xc74d3` was not traced (the setup code around `0x607303` / `0x60b2a0` writes a struct near
  `0xc74d0`).

## 2. Which input is on which channel (verified offline; names partly hypothesis)

From DSP0's system graph (`0x600000`): each send's input buffer and the input primitive that wrote it. Receivers
from `analysis/busmap.py --all`.

| Link ch | DSP0 send (member) | Source primitive (DSP0 member, init ch) | Source (name) | Received on DSP1 by |
|---|---|---|---|---|
| 0..19 | 83..111 | stereo buses 0..9 (path outputs / output destinations) | path audio | system graph / `0x6001c7` |
| 20..23 | 154, 152, 150, 185 | (system mixes) | not mapped | system graph |
| 24, 25, 26, 27 | 158, 8, 156, 15 | `0x2a97` ch 0..3 (m6, 7, 13, 14) | **Returns 1..4** | system graph 53..59 → mono buses 4..7; `0x6001c7` |
| 28 | 113 | mono bus 8 (written by m22 from Mic `0x2a96` ch 0) | Mic (confirmed on the unit by GK11's reroute) | `0x6001c7`, `0x6001c8` |
| 29 | 142 | `0x2a94` ch 2 (m140) | **Guitar** (verified: the GK key) | `0x6001c7`, `0x6001c8` |
| 30, 31 | 148, 146 | `0x2a9a` ch 0, 1 (m147, 145) | **Variax** (two channels; ch 1 likely Variax Mags) | `0x6001c7`, `0x6001c8` |
| **32** | 144 | `0x2a96` ch 0 (m143) | raw Mic | **nobody** |
| 33 | 139 | `0x2a95` ch 0 (m136) | **Aux** | `0x6001c7`, `0x6001c8` |
| 34, 35 | 135, 133 | `0x2a98` ch 0, 1 (m134, 132) | **Digital in (S/PDIF) L / R** | `0x6001c7` |
| 36, 37 | 131, 128 | `0x2a9b` ch 0, 1 | USB in 1/2 (`0x2a9b` = USB input, hxtra) | system graph 119 / 121 |
| 38..41 | 125, 123, 121, 119 | `0x2a9b` ch 2..5 | USB in 3/4, 5/6 | `0x6001c7` |
| **42, 43** | 117, 115 | `0x2a9b` ch 6, 7 | **USB in 7/8** (computer playback 7/8) | `0x6001c7` only |

**Names (2026-12-14, verified offline from code, names inferred):**
- The readers' code (ISA `0x8ce55`..`0x8cf10`) shows two port kinds. The codec is one 8-slot TDM buffer at
  `DM(0xc74db)` (stride 8): `0x2a97` ch 0..3 = slots 0, 1, 5, 4; `0x2a95` = slot 2; `0x2a96` = slot 3 (Mic);
  `0x2a94` = slots 6 / 7. `0x2a94` ch 2 blends the two (a peak follower switches between two ADC gains): the
  Guitar input's dual-ADC. The two 2-slot digital ports are `DM(0xc7e9e)` (`0x2a98`) and `DM(0xc7ea0)` (`0x2a9a`).
  USB is a separate 8-slot buffer `DM(0xc74dc)`, realigned by a marker bit (`0x2a9b`).
- DSP0's input selector `0x600002` builds **Multi as the sum of `0x2a94`, `0x2a95` and `0x2a9a`** (members
  0..16, the 3-input sum `0x251f`). Multi is Guitar + Aux + Variax, so `0x2a95` = Aux and `0x2a9a` = Variax.
- `0x2a98`'s port `0xc7e9e` is the same one the S/PDIF output writer `0x2aae` uses (DSP1 members 179 / 181, the
  Digital output section), so `0x2a98` = S/PDIF in. The Floor has no other digital input.
- The remaining 4-channel analog reader `0x2a97` feeds mono buses 4..7 (the FX Loop returns) through members
  11 / 12 / 18 / 19 (`0x25e6` bus writes 4..7), so it is Returns 1..4.
- The selector also reads `0x2a9b` ch 2..7 only (USB 3/4, 5/6, 7/8), which matches the Input block's USB options.

What DSP0's system graph does to an input **before** it sends it (DSP1 hears that, a reader on DSP0 doesn't):
Mic ch 28 goes through `0x102` (member 21, enabled by a port: a Mic filter); ch 32 is the raw Mic. USB 1/2 get
`0x80` (members 127 / 130). Aux (136..138) and Guitar (140 / 141) have enable-switched copies (zeros or the
Variax in place of the jack).

## 3. DSP1 (path 2): any source, stock parts (verified offline + inferred)

- DSP1's path-input selector `0x6001c7` is a **block-level** composite that receives link 24..35, 38..43 itself:
  stock already reads inputs inside a DSP1 block with `0x232b`. (verified)
- Channel 32 isn't received, but channels 31 and 33 are, so the contiguous frame carries 32 too. A receive on 32
  reads what DSP0 sends there. (inferred, strong)
- So a keyed block on path 2 = one `0x232b` member (DM 1, PM 0) whose channel the Key knob writes (pid 1). Self =
  member disabled, as now. **No buses, no system-graph members, no Peek / Overwrite** for DSP1. (inferred)
- Order on DSP1: receives 21..59, path graphs `0x600003` / `0x600005` at members 73 / 108, outputs from 144, USB
  outs 214..225, phones 238. A tap bus written by a path-2 block is read by the outputs in the same cycle.
  (verified)

## 4. DSP0 (path 1): the catch

- DSP0's path graphs are members 36 (`0x600003`) and 71 (`0x600005`); the input sends run at 113..158 (only
  Returns 2 / 4, ch 25 / 27, are sent before, at 8 / 15). (verified)
- A receive on DSP0 reads DSP0's *receive* frame (DSP1 → DSP0). No graph sends from DSP1, so that frame carries
  nothing useful. Reading DSP0's *send* frame from a block gives the previous fill of that buffer (one or more
  blocks late, depending on the ring depth: not measured). (inferred / hypothesis)
- DSP0's own input selector `0x600002` instead holds the hardware readers (`0x2a94`, `0x2a95`, `0x2a96`, `0x2a97`,
  `0x2a98`, `0x2a9a`, `0x2a9b`) as members, and the first gate-key test (GATE_KEY_TEST.md, passed on the unit)
  ran `Guitar_In` inside the gate block on DSP0. So a hardware reader inside a block works on DSP0, but the same
  composite also runs on DSP1, which has no inputs.

**Options for DSP0**, best first:
1. **InputTap** (custom primitive, about 30-40 instructions): state = link channel (pid 1, as `0x232b`, so the knob
   and the blob are the same). On DSP1: copy `DM(0xc74d3) + 16 * ch` (the stock receive's code). On DSP0: call
   the stock hardware reader for that channel (a 44-entry table: reader process address + its channel), zero
   latency. Needs to know which DSP it runs on: a flag word set by code that only runs on DSP1, e.g. ListenRead
   (DSP1 member 238, already custom) or a registry wrap of an output writer (`0x2aa8`..`0x2aae` only run on DSP1).
   Now simulated: see section 4a.
2. Read DSP0's send frame (simpler code, no DSP test), accepting one or more blocks of key latency (0.33 ms each)
   if the ring allows it. Needs the ring depth first; a late key costs a gate's attack.
3. Keep the GK6 bus for the Guitar on DSP0 and use InputTap only for the rest: mixes two designs; not
   recommended.

## 4a. InputTap: DSP identity and the simulator (2026-12-14)

**Which DSP am I (verified offline):** the boot code has a stock flag. `0x609daf` reads bit 13 of the pin
register `0x1c31` and stores `DM(0xc7360)` = 0 or 1 (its only two writes). The port setup at `0x60b27e`, called at
boot from `0x60b8fa`, branches on that word. Only the non-zero side sets up port 2 (`0xc74dd` / `0xc74de`), the
4-slot port that output writer `0x2aad` uses (the Digital section, DSP1 members 194 / 196, in DSP1's graph only).
So **`DM(0xc7360)` = 1 on DSP1, 0 on DSP0** (inferred, strong). It is set before the ports start, so before any
block runs. No direct caller of `0x609daf` was found in the disassembled ranges (likely a function pointer); that
doesn't matter, since the port setup reads the value. No custom flag or extra member is needed.

**The dispatcher (verified offline, `0x8cbd1`):** each member is called with `B15` = process, `B0` = DM state,
`B8` = PM state, `B1` / `B2` = in / out buffers, reloaded from the member record every call. I7 is the member
list pointer (not a stack) here: never touch it. A primitive may move I0 (the next call reloads it).

**Correction (2026-12-14, later): `0x238f` is used on the Floor** by the I/O-pair graphs in Entries 6 / 7
(16 member records in Entry 7), so the draft's place is not usable; the code and test stand, the location moves
(v2 in `GATE_KEY_PORT_PLAN.md`, step 0: regions `0x100` + `0x209`).

**InputTap (drafted, simulated): `floor/sim_input_tap_draft.py`:**
- 44 instructions in unused primitive `0x238f`'s on-chip code (`0x8d48f`..`0x8d4bb`, 45 instructions, no branch
  from anywhere else into it). Registry row (planned): `0x238f`'s own row `0x2001e0` →
  `[0x238f, 0x60fd4d, 0, 0, 0x611246, 0x8d48f, 4, 0]`. Init `0x60fd4d` is the stock 4-word DM clear
  (row `0x236`), and control `0x611246` is the link receive's (pid 1 = state word 0 = the channel).
- State: word 0 = link channel (the same numbers as section 2); words 1..3 = the stock reader's own state (the
  Guitar reader's ADC blend keeps 2 words, cleared at init as stock does).
- DSP1: a tail jump into the stock receive `0x8da35`. DSP0: a compare chain picks the stock reader, writes its
  channel into word 1, moves I0 by 1 and tail-jumps into it; any other channel writes 16 zeros.
- Simulator (stock image, the stock reader code unchanged): both DSPs, channels -2..69 and 0x7fffffff, 4 cycles
  each (2 loud, to move the Guitar blend). **ALL PASS**: InputTap's output equals the stock reader's output
  (DSP0) or the stock receive's (DSP1) bit for bit; the Guitar blend state matches over the cycles; the registers
  left equal the stock code's except R0..R2 / I0; it writes only its output and its own state words; unknown
  channels are silent. At most 294 instructions a call (the Guitar path; the stock reader alone ~280). Two
  deliberately broken copies (wrong Guitar channel, Returns off by one) fail the test, so it catches those.
- The simulator lacked the fractional multiplies the Guitar reader uses (`MRF = Rx * Ry (SSF)`,
  `Rn = MRF - Rx * Ry (SSF)`, `Rn = Rx * Ry (SSF)`). The draft adds them for itself; `tools/sharc/ssim.py`
  is unchanged.

**Still hypothesis (unit only):** that the readers' DMA buffers are valid at the time a path block runs (they are
for the stock selector, which runs before the path graphs, so very likely); real CPU cost per keyed block;
that DSP1's frame carries ch 32..43 the same cycle (stock path 2 inputs use it, so yes for 33..43).

**Differences between the DSPs a user might notice:** Mic (ch 28) is filtered on DSP1 by member 21 when that
filter is on, raw on DSP0; for the Key use **ch 32 (raw Mic) on both** if RTA doesn't take 32 (see 5), else 28.
USB 1/2 (36 / 37) pass `0x80` on DSP1 only. Guitar = the 1/4" jack on DSP0 but follows the Variax-as-guitar
copy on DSP1. None of this matters much for a key. For Return-from-input routing (section 5) it would, so check it there.

## 5. What it means for each roadmap item

| Item | DSP1 members | Other resources | Notes |
|---|---|---|---|
| Key sources (any input, any block, mixed sources) | **0** (GK's appended 243/244 come back) | InputTap code (on chip); per keyed block 1 member, DM ~1-2 | replaces Peek / Overwrite and bus 8 for the key. Key knob values: stable numbering (Self 0, Guitar 1, then appended) |
| Key on more dynamics models | 0 | blob / map work per model (KEY_DYNAMICS_PLAN.md) | unchanged by this research |
| Key Listen | 0 (199/200 reuse with the phones menu) | link 2/3 + stereo bus 11 (as GK14) | source-agnostic: it plays whatever the key is |
| **Headphones Monitor + Digital in (owner: the priority, 2026-12-14)** | **0** | ListenRead (238) also adds frame ch 34/35 (S/PDIF L/R, verified above) when chosen | selection in a DSP1 DM word (one word, GK32I's rule). The S/PDIF input only carries audio when a source is clocked in |
| Headphones Monitor + USB 7/8 (computer playback) | **0** | the same code with frame ch 42/43 | second, once Digital works |
| RTA: selected block pre / post to USB 8 | **0** | DSP0: the tap writes free mono bus 9, sender member 113 (raw Mic on ch 32, received nowhere) sends it instead (type / init swaps, DSP0 DM must balance); DSP1: the USB 8 writer (`0x2aac` ch 7) type-swapped to "stock, or frame ch 32 + DSP1 bus 9 while RTA is on"; ARM: block-selection hook + a pre / post setting | owner accepts losing one DI / re-amp channel on USB 8 while RTA is on |
| Return / FX Loop from USB in or Digital in | 0 | InputTap member in the Return composites + a source option | per Return / Loop model |
| Send / FX Loop to USB out or Digital out | 0 | a stereo-bus write member in the Send composites, to the bus that already feeds that output (stereo 2..9, mapping to do) | mixes with a path output already sent there |

## 6. The 245 cap (not found, time-boxed)

One pass over the DSP code for compares against 0xf5 / 0xf6 found only an effect's init (`0x605f5f`, floats
nearby) and a dispatch table (`0x6089e5`): neither is a graph limit. DSP1 still has 24 of 31 DM spare at 245, so
it isn't the system-graph heap. With InputTap the roadmap no longer needs DSP1 members, so this can wait.

## 7. Code space for new primitives (verified offline, `analysis/deadcode.py`)

Unused stock primitives whose on-chip code nothing else branches into (ISA): `0x100` 38 instructions at `0x8d0a5`
(our Overwrite uses the id, not this code), `0x238f` 45 at `0x8d48f`, `0x0838` 46 at `0x8d0dd`, `0x000e` / `0x205`
61 at `0x8d4c0` (shared by two unused rows), `0x2392` 51 at `0x8d29c`, `0x0209` 21 at `0x8d3c1`; plus `0x20f` /
`0x105` (Listen) and `0x104` (kept stock). **Correction (2026-12-14): `0x000e` / `0x0205` is not dead**: a used
primitive whose code starts at `0x8d4bc` jumps into it at `0x8d4c3`; don't use it. `0x0838`, `0x2392`, `0x0209`
have branch targets inside them (`0x8d0e0` / `0x8d101`, `0x8d29e`, `0x8d3d5`): check that these come only from
their own code before using them. **Later correction:** `0x838` isn't dead (the live primitive at `0x8d0cb` calls `0x8d0e0` / `0x8d101`),
`0x2392` is entered from `0x8d299`, and `0x238f` / `0x000e` / `0x104` / `0x87` are used by Entries 6 / 7 (the I/O
pair graphs, not checked by `deadcode.py`). Clean: `0x100` (38) and `0x209` (21). Unused registry ids for them: `0x238f`, `0x0838`, `0x2392`, `0x000e`, `0x0205`, `0x0209`,
`0x2ab6`, `0x021f`, `0x012c`, `0x0087`, `0x020d`. On hx-unbound-floor main, the NAM kernels use only `0x128`; the
build's stream-overlap check (`stage_bus_peek.OWN` style) must still run on every region used.

## 8. Next (offline, no flashing)

1. ~~Input names~~ done (section 2). 2. ~~InputTap in `ssim`~~ done (4a). 3. ~~DSP identity~~ done (4a).
4. Map stereo buses 2..9 to outputs (Output block destinations) for Sends.
5. Rewrite the gate-key port plan around InputTap (bus peek dropped) and get the owner's approval.
6. Phones Monitor + Digital in: read ListenRead's current selection word and plan the extra frame read
   (DSP1 only, no members).

A first unit test for InputTap would be a Hard Gate Mono with Key = Guitar / Aux / USB 3 on both paths.
