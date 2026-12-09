# Test build 2 plan: Hard Gate Mono with a Key switch (Self / DI), both paths

Status: **build 2 tested on the unit 2026-11-18: path 2 works, path 1 doesn't** (results below).
**Build 3 PASSED on the unit (reported 2026-11-22)**: boots, presets on both paths, Key Self = stock, DI on path 1 and path 2, save/power-cycle/older presets, USB, loops, headphones options. Mic on path 2: **passed 2026-11-24 on GK11** (same Mic route as build 2; see below). Build 3: `build_floor2.py <stock> --phones-menu --gate-key` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY3_TEST.hxf` (MD5
`9ac544ae95dfc4ba54004e499b661757`). Only DSP0's system graph differs from build 2 (see "Build 3").
KernelCheck, l6ia_verify ALL OK, partitions fit, guard and IR-title tests pass; DSP0 members decoded
from the packed file. Follows [GATE_KEY_TEST.md](GATE_KEY_TEST.md) (passed on the unit). Background:
[IDEAS_KEY_AND_CABS.md](IDEAS_KEY_AND_CABS.md). Base: `--phones-menu`; replaces `--gate-key-test`.

Build 2 (not flashed again): MD5 `951dbe69af37b66182c1896378ee948f`, DSP0 members 22/112/113/140
swapped as in the table in section 1.

## Results of build 2 on the unit (2026-11-18)

| Step | Result |
|---|---|
| 1. Boots, presets on paths 1 and 2 | OK |
| 2. Key knob with Self / DI | OK |
| 3. Self = stock gate | OK |
| 4. DI on path 1 | **fails: the gate stays closed** (its key is silent) |
| 5. DI on path 2 | OK |
| 6. Save, power-cycle, older presets | not reported separately |
| 7. Mic on path 2 | **passed 2026-11-24 on GK11**: Mic on path 1 and path 2, Multi (Mic + guitar), a Key DI gate on path 2 ignores the Mic |
| 8. HX Edit block drag | the preset survives, **Key resets to Self** |
| 9. USB, loops, headphones options | OK; Master Volume not checked; DSP load seems fine |

**Why path 1 failed.** In build 2, DSP0's system graph read mono bus 8 itself (member 140, to send
the guitar on link channel 29), so bus 8 had two readers there: that member and the gate. Stock never
has two readers on one bus (every mono bus id has one reader per DSP), and DSP1, where the gate was the
only reader, worked. The bus read and write primitives' process code is a 4-instruction stub (registry
`0x2618` -> PM `0x8d93b`, `0x25e6` -> `0x8dc1f`, both read the state word and DM `0xe3f4d` and return),
**Confirmed in ssim on the Floor's stock code** (2026-11-18, after hxtra's `sharc/cores/gates.md` found
the same on the Stomp): with a valid bus number in its state word (DM `0xe3f40` holds the bus count, 12,
so ids 0..11 exist; the first run used an out-of-range state and returned early), the mono read
copies the bus's 16 samples (DM `0xe7090..` for bus 8) to its output **and zeroes them**; the mono
write **adds** its input into them. So member 140 emptied bus 8 every cycle before the gate read it.

Consequences:
- One reader per bus per DSP, always. **Only one DI-keyed block per DSP** can read bus 8: a second
  gate on the same DSP with Key = DI would get silence. Fine for this test; Noise Gate and compressors
  need a fix first (see below).
- With no DI reader on a DSP the bus keeps adding the guitar up (as stock FX return buses do without an
  FX Loop block). Switching Key to DI then gives the key one 16-sample burst at first: harmless.
- Ideas for more than one reader: a reader block that writes what it read back to the bus (pass-along),
  with the system graph draining the bus before it writes; or separate buses 9..11 per block kind;
  or hxtra's way (below).

**HX Edit (step 8).** A whole-preset rewrite keeps the preset and the block but drops the unknown
parameter's value (back to its default). So any knob we add is lost on such a rewrite. This matters for
the cab Link knob (IDEAS_KEY_AND_CABS.md).

## hxtra's Noise Gate sidechain (pulled 2026-11-18), compared

hxtra 1.2 (`docs/research/features/gate-sidechain.md`, `src/sharc/gate_sc.asm`) keys the Noise Gate from
the Input block, on the Stomp, with SHARC code: a wrapper on the Input block's meters copies the input
into a global capture, and a wrapper on the gate core `0x2720` overwrites its key buffer from it when the
block's knob (pid 100) is On. No graph change, no new bus.
- For the Floor it doesn't carry over as is: the capture would exist only on the DSP that runs the
  Input block's meters (DSP0 for path 1's input), and DSP1 has no input of its own. Path 2 would still
  need the link. It also needs SHARC code room (Block 3), which the NAM kernel uses on this build.
- Useful facts from it: the destructive read above; the core's key is the buffer right after the signal
  (`I1 + 16`), as our gate wiring already has; HX Edit doesn't show an added knob (as our test 2 found);
  their Input SC needs a cable in the guitar input (ours too: the Floor's Guitar_In behaves the same
  way, unverified); their notes say a block whose model blob gets a new sub-binding goes dead (ours adds
  none); `tools/sharc/visa_dis.py` now disassembles the VISA control code.

## Build 3: no system reader on DSP0's bus 8

Link channel 32 (DSP0 members 143/144, the raw Mic) has no receiver in any composite. Build 3 uses that
pair, keeps the guitar source and channel 29 stock, and moves the raw Mic send earlier:

| Member | Stock | Build 3 | DM |
|---|---|---|---|
| 22 | Mic -> write mono bus 8 | Mic -> **send on link channel 28** directly | 1 -> 1 |
| 112 | read mono bus 8 | **Mic_In raw** -> buffer 0 | 1 -> 0 |
| 113 | send link channel 28 | **send link channel 32** | 1 -> 1 |
| 140..142 | Guitar_In / Variax tap / send ch 29 | stock | |
| 143 | Mic_In raw -> buffer 0 | the same, -> **buffer 1** (unused until 163 writes it) | 0 -> 0 |
| 144 | send link channel 32 | **write mono bus 8** from buffer 0 (the guitar from 140, or the Variax via 141) | 1 -> 1 |

DSP0 DM -1, heaps unchanged. Bus 8: one writer per DSP (DSP0 144, DSP1 244), no reader in either system
graph; the gate is its only reader on both DSPs. Bus 8 now follows the input selection on both DSPs
(the Variax too), as channel 29 does. Gate, model blob, Entry 4 and Entry 0: as build 2.

On the unit: steps 1, 4, 5 and 9 again (4 is the one that failed); 7 when a mic is at hand (the Mic now
reaches DSP1 from member 22).

## What you get

Hard Gate Mono gets a 6th parameter, **Key: Self / DI** (default Self).

- Self: exactly the stock gate.
- DI: the gate's detector listens to the dry guitar input. Works on **path 1 and path 2**.
- Presets saved before this build load as Self.

## How it works

### 1. The dry guitar on mono bus 8, on both DSPs

The stock FX Loop blocks already read internal mono buses from inside a block on either DSP
(returns are mono buses 4..7, written by both system graphs). The gate does the same with a
**mono bus 8** that carries the guitar on both DSPs.

- **DSP1**: mono bus 8 is unused. Two members are appended to its system graph: receive link
  channel 29 (the guitar, already sent by DSP0 for path 2's input) and write it to mono bus 8.
  Cost DM +2 of DSP1's 34 spare words, PM 0.
- **DSP0** has no spare DM: the NAM build sizes the heaps exactly to the larger graph, which is DSP0's,
  and the NAM kernel sits right after them. Bus 8 there carries the Mic input only so that it can be
  sent to DSP1 (written by member 22, read by 112 and sent on link channel 28 by 113). Four records
  change, with the same member count and the same DM total:

| Member | Stock | New | DM |
|---|---|---|---|
| 22 | Mic -> write mono bus 8 | Mic -> **send on link channel 28** directly | 1 -> 1 |
| 112 | read mono bus 8 | **Guitar_In** (always on) | 1 -> 3 |
| 113 | send link channel 28 | **write mono bus 8** | 1 -> 1 |
| 140 | Guitar_In (enabled by port 37) | **read mono bus 8** (same enable) | 3 -> 1 |

So Mic still reaches DSP1 on channel 28, and channel 29 still carries the same guitar (now copied from
bus 8, same block). None of these members is referenced by DSP0's model blob (checked). Note: with a
Variax as the guitar source, DSP1's channel 29 follows the input selection, but DSP0's bus 8 is always
the 1/4" guitar input.

### 2. The gate block

| Member | Now | New |
|---|---|---|
| 0 | input | input |
| 1 | tap: self -> buffer 1 | tap: self -> buffer 1 |
| **2** | | **read mono bus 8 -> buffer 1**, enabled by root port 0 (= Key) |
| 3 (was 2) | gate core [0, 1] -> 0 | same |
| 4 (was 3) | Level | same |
| 5 (was 4) | output | output |

A disabled member doesn't run, so with Key = Self buffer 1 keeps the tap and the block is the stock
gate. Composite root ports 0 -> 1. The enable binding is a 3-word connection record as stock blocks
use (AM Ring Mod's member 4 is the template: one member enabled by root port 0).

Model blob 11: the paths to the core and Level (pool words `[3]`, `[4]`) and the node tree's slots
3/4 move to 4/5. New: one parameter-map input node for Key's slot, a writer to root port 0 (op 1,
like the Ring Mod's), and a root default pin for port 0 = 0. Same method as the headphones menu,
checked with the same evaluator: Key 0 -> port 0 off, Key 1 -> on; the knob writes stay as stock.

### 3. The Key parameter

- Entry 4: a 6th parameter record on `HD2_GateHardGateMono`, int list Self / DI, default 0, with its
  strings; the model's parameter-count meta +1 (hxtra `patch_comp.py` `e3_add_knobs`, used on the
  Stomp).
- Entry 0: the Model Info Table row for the model counts 6 parameters (hxtra `e0_set_param_counts`;
  the Floor's table address from the NAM build's Entry 0 work).

## Offline checks

- Stock bytes of every record changed, on both DSPs and in the gate.
- DSP0 DM/PM sums unchanged; DSP1 +2 DM within the heap; PM unchanged on both.
- Both system graphs: every member other than the four on DSP0 and the two appended on DSP1 is
  byte-identical; mono bus 8 has exactly one writer per DSP; link channel 28 and 29 each sent once.
- Model blob 11: evaluator truth table for Key 0/1; knob paths resolve to the same member types as
  stock.
- Entry 4 parses with the new parameter; Entry 0 count; KernelCheck, l6ia_verify, guard and IR-title
  tests; the menu build without the new flag stays byte-identical.

## Risk

| | |
|---|---|
| ARM | one count in a data table; no code |
| DSP | both system graphs change (DSP0 DM-neutral swap). Worst likely: no guitar on path 2's input or no Mic on path 2 (wrong link change), or the DSP refusing a graph (silence/splash hang) |
| HX Edit | unknown parameter on a known model. A whole-preset rewrite from HX Edit may reset Key to Self, or (worst case) the unit may refuse that preset. Tested below on a scratch preset. The answer also decides the cab Link knob |
| Recovery | reinstall the menu build; footswitches 6 + 12 at power-on, stock 3.80.0 |

Overall: **medium**.

## On the unit

Headphone level low.

1. Boots; presets load and sound as before (paths 1 and 2, guitar input on path 2).
2. Hard Gate Mono shows a 6th knob, Key, with Self and DI.
3. Key = Self: the stock gate (after an amp, the hiss holds it open as before).
4. Key = DI on **path 1**, after a high-gain amp: as in test 1.
5. Key = DI on **path 2** (path 2 input Guitar), same check.
6. Save, power-cycle: Key keeps its value; an older preset with Hard Gate Mono loads as Self.
7. If you have a mic: Mic on path 2's input still works.
8. **HX Edit test**, on a scratch preset only: Hard Gate Mono with Key = DI plus two other blocks. In
   HX Edit drag a block from one slot to another (this makes HX Edit rewrite the whole preset). Then
   on the unit: is the preset still there, and is Key still DI?
9. USB playback, Master Volume, FX loops, headphones options, DSP load as before.

Before installing other firmware: Headphones Monitor back to 1..3.
