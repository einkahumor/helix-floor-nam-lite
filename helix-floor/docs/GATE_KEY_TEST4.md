# Test build 4 plan: any number of DI-keyed Hard Gates per DSP

Status: **FAILED on the unit 2026-11-22: "boot failure, entered update mode!"** (2026-11-24: most likely DSP1's member count,
243 -> 246; test 13 failed the same way at 248, every booting build has at most 245; see KEY_LISTEN_TEST13.md), and the Floor didn't
show on USB (the Mac listed no USB device at all). Recovery: footswitches 6 + 12 at power-on, then
build 3 with the Updater.

**What's new in build 4 that stock never does** (scan of every composite in Blob 0): in stock, within one
composite a mono or stereo bus is never read before it is written, and no block composite both reads and
writes the same bus (only the two system graphs touch a bus both ways, always write first). Build 4 adds
exactly three such cases: DSP0 143 (drain) before 144 (write), DSP1 243 before 245, and the gate's member 2
(read) before 3 (write back). Build 3 has none and boots. **Leading suspect, not proven.** The bus
primitives' own setup (VISA, `visa_dis.py`) has no ordering logic: the read's init calls `memset`
(`0x8c6cf`, PM) on its state and then on all 12 mono buses (`0xe7012`, 0xc0 words), the write's init on its
state only. So if something refuses the order, it's the graph code around them (not found).
Other differences from build 3, less likely: the gate's two members share one root-port target word
(`[0, 0]`); DSP1's drain shares its output list with stock member 45.

Next design (see the end): keep every graph in shapes stock uses. **Superseded by [GATE_KEY_TEST6.md](GATE_KEY_TEST6.md)** (on-chip Peek/Overwrite wrappers, not DDR2).

Built 2026-11-22. `build_floor2.py <stock> --phones-menu --gate-key-multi` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY4_TEST.hxf` (MD5
`7f7c8310eeb4b6dc8dcf8631b96aa53f`). Code: `floor/stage_gate_key2.py --multi`. All the offline checks
below pass in the build (KernelCheck, l6ia_verify ALL OK, guard and IR-title tests); `--gate-key` still
gives build 3's MD5 `9ac544ae…`; DSP0 143/144, DSP1 243..245 and the gate's 7 members decoded from
the packed file. Builds on build 3 ([GATE_KEY_TEST2.md](GATE_KEY_TEST2.md), passed on the unit).
Background: [IDEAS_KEY_AND_CABS.md](IDEAS_KEY_AND_CABS.md) item 4.

**Simulated** (ssim, the Floor's stock process code of `0x2618` / `0x25e6`, bus 8 = DM `0xe7092..0xe70a1`,
the code using `I1`/`I2` with `B` = `I`): a write adds (1..16 then 100..115 -> 101, 103, ...); a read
returns the block and zeroes the bus; read, write-back, read again gives the same 16 samples; drain
then write leaves exactly the written block.

## Why

A mono bus read copies the bus's 16 samples **and zeroes them**; a write adds into them (simulated on the
Floor's stock code, GATE_KEY_TEST2.md). In build 3 the first DI-keyed gate on a DSP empties bus 8, so a
second one on the same DSP hears silence.

## How

1. **Pass-along in the block.** After reading bus 8 into its key buffer, each DI-keyed gate writes that
   buffer straight back to bus 8. The bus is empty after the read, so the write leaves exactly the
   same samples for the next keyed block. Both members are enabled by Key (root port 0): with Key =
   Self neither runs and the block's own signal never reaches the bus.
2. **Drain before the write, in each system graph.** Without it, the system writer would add the new
   guitar on top of what the last keyed block put back. A bus 8 read into a dead buffer, placed
   right before the writer, empties the bus first. With no block able to run between the two, every
   block sees exactly one copy of the current guitar, wherever the blocks run in the cycle.
   (If writes actually overwrite rather than add, the drain is just harmless and pass-along still works.)

Stock precedent: the FX Send block writes a mono bus from inside a block (`0x6000e2` member 8), and
DSP1's system graph reads it later (members 202..211) for the Send jacks.

## Changes against build 3

### DSP0 system graph (`0x600000`)

| Member | Build 3 | Build 4 | DM |
|---|---|---|---|
| 143 | Mic_In raw -> buffer 1 (output unused) | **read mono bus 8 -> buffer 1** (the drain; buffer 1 is unread until member 163 writes it, checked in build 3) | 0 -> 1 |
| 144 | write mono bus 8 from buffer 0 (the guitar) | same | |

DSP0's DM goes back to exactly the stock total (build 3 was -1). The Mic route (22, 112, 113) is
unchanged from build 3.

### DSP1 system graph (`0x600001`)

The two members build 3 appended become three, in this order: **243 read mono bus 8 -> buffer 0**
(the drain; buffer 0 is last read by member 229), **244 receive link channel 29 -> buffer 0**, **245
write mono bus 8 from buffer 0**. DM: stock + 3 (34 spare). The drain's template is stock member 202.

### Hard Gate Mono (`0x6000e0`)

| Member | Build 3 | Build 4 |
|---|---|---|
| 0 | input | input |
| 1 | tap: self -> buffer 1 | same |
| 2 | read mono bus 8 -> buffer 1, enabled by Key | same |
| **3** | | **write mono bus 8 from buffer 1, enabled by Key** (template: the FX Send's member 8) |
| 4 (was 3) | gate core [0, 1] -> 0 | same |
| 5 (was 4) | Level | same |
| 6 (was 5) | output | output |

Model blob: the core and Level paths and node-tree slots move one more (stock 2/3 -> 4/5); Key's
parameter-map nodes are unchanged (they drive root port 0, which enables both members). Entry 4 and
Entry 0: as build 3.

## Offline checks (in the build)

- Every build 3 check, adjusted for the member counts.
- Per DSP system graph: bus 8 has one writer and one reader, and the reader comes right before the writer
  (DSP1: only the channel 29 receive between them).
- DSP0 DM total = stock; DSP1 = stock + 3, within the heap; PM unchanged on both.
- The gate: members 2 and 3 both carry the 3-word enable on root port 0; member 3 reads buffer 1; every
  other member as build 3.
- Simulator (ssim, the Floor's stock read and write code): a bus holding a block of samples, read then
  written back, holds the same samples; a second read gets them. And drain then write leaves exactly
  the written block.
- Model blob evaluator: Key 0 -> port 0 off, Key 1 -> on; knob paths resolve to the stock member
  types.
- `--gate-key` without `-multi` still gives build 3's MD5 (`9ac544ae…`); KernelCheck, l6ia_verify,
  guard and IR-title tests.

## Risk

| | |
|---|---|
| ARM | none beyond build 3 |
| DSP | small changes next to members already proven on the unit. Likely failures: the second gate's key silent (pass-along doesn't work as simulated), or the key twice as loud / growing (the drain doesn't work), so the gate opens too early or stays open. No silence or splash hang expected; recovery as always |
| Recovery | reinstall build 3; footswitches 6 + 12 at power-on, stock 3.80.0 |

Overall: **low to medium.**

## On the unit

Headphones low. "Opens on playing, closes on hiss" is the check from the earlier tests.

1. Boots; presets as before on both paths.
2. Regression: one Hard Gate, Key DI, after a high-gain amp, on path 1 and on path 2: as build 3.
3. **Two keyed gates on one path**: Gate A (Key DI, Threshold very low so it's always open) -> amp ->
   Gate B (Key DI, normal Threshold). Play: sound must come through (if B's key were silent, B
   would stay shut). Stop: B closes on the hiss. Then swap which gate has the normal Threshold. Do
   it on path 1, then on path 2.
4. **Three keyed gates** on one DSP, two of them on the parallel lane (path 1A/1B split): each behaves
   as in step 3.
5. A Self gate between two DI gates: the Self one behaves stock, the DI ones as in step 3.
6. Key DI on a single gate: does it open noticeably earlier or stay open more than in build 3? (It
   shouldn't; if it does, the drain isn't working.)
7. Save, power-cycle; older presets load as Self.
8. USB playback, FX loops, headphones options as before.
9. Mic on path 2, when you have a mic (route unchanged since build 2).

Before installing other firmware: Headphones Monitor back to 1..3.

## After the failure: designs that stay in stock shapes

- **Non-destructive read of bus 8, in DSP code** (hxtra's registry-wrap technique, verified on the
  Stomp): wrap the mono bus read so that for bus 8 it writes the block back after the stock read, and
  the mono bus write so that for bus 8 it zeroes the bus before the stock add (overwrite). The graphs
  stay exactly as build 3 (one write in each system graph, reads only in blocks). Needs a little PM and
  DM for code on a build where the NAM kernel is tight: check the room first.
- **Link receive is not destructive**: channel 29 already has several receivers on DSP1 (path inputs and
  build 3's member 243). Covers DSP1 only, since the block doesn't know which DSP it runs on.
- **A bisect** (drains only / write-back only): two more installs that may each need a recovery.
- New build check from now on: no composite reads a bus before writing it, and no block both reads and
  writes one, unless stock does the same.

## DSP code route: findings (2026-11-22, offline)

**The stock bus code** (PM, ISA, `visa_dis.py --pm`), both 24 instructions:
- Read `0x8d93b`: state word = bus number (checked against the count at DM `0xe3f4d`, 12); bus base
  `0xe7012 + 16 * bus` (bus 8 = `0xe7092`), read through `B12`/`PM(I12, M12)` with `L12 = 0x14`, `M12 = 2`;
  output to `DM(I2, M2)` with `L2 = 0x10`; SIMD (`MODE1` PEYEN, saved at DM `0xe3d32`), 8 loop turns x 2
  lanes. The loop body is the copy plus `PM(-4, I12) = R0` (R0 = 0): **that store is the zeroing.**
- Write `0x8dc1f`: same setup, input from `DM(I1, M1)`, `F15 = F0 + F1`, `PM(-4, I12) = R15`: **adds**.
- Their init functions (VISA): `memset` (`0x8c6cf`) of the state word; the read's also clears all 12
  mono buses (`0xe7012`, 0xc0 words) when a reader is set up.

**So two small primitives do it, copies of the stock code:**
- **Peek** = the read without the zeroing store (any number of readers, nothing emptied).
- **Overwrite** = the write storing the input instead of the sum (the bus holds this cycle's guitar,
  no drain needed).

Graphs then keep build 3's shapes exactly (proven on the unit): DSP0 144 and DSP1 244 become Overwrite,
the gate's member 2 becomes Peek. No new members, no drains, no write-back, no read-before-write.

**Room for the code:**
- On chip after the NAM kernel (current layout): R3 1, R1 8, R2 26 normal words free. Each primitive is
  about 15 instructions (22.5 words): one fits, two don't.
- **DDR2 after the moved Heap 6: `0x325df4..0x328000` (~8.7K words), below heap c.** The current kernel
  puts its tables after Blob 0 instead (`tables_base`), so nothing in the build uses it (as in
  FINDINGS: assumed free by an occupancy scan of the stock code). The stock VISA code runs from the same
  DDR2 (`0x300000..0x30dac0`, short-word `0x600000..`), and 48-bit instructions are valid VISA as is
  (hxtra `visa.md`), so code at `0x325e00` (short-word `0x64bc00`) should run like the stock control
  functions. Slower than on chip, but ~15 instructions a call.
- Registry: two unused primitive ids (FINDINGS: 16 unused; not `0x4e`/`0x4a`/`0x50`, `0x128` is NAM),
  rows `[id, init, 0, 0, ctrl, process, 1, 0]` with the stock write's init/ctrl (`0x611b68`/`0x611b4f`:
  they only set the state word = bus number) and our process addresses. Entry 2 has 5,316 bytes spare.

**Unknowns / risk:** custom code in DDR2 is new to this project (first test would show it); a wrong
register or mode would hang the DSP (boot failure, recovery as today). Offline: ssim runs the two
primitives (ISA) against stock reads/writes and the gate's sequence.
