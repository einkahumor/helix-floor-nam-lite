# Test build 6 plan: any number of DI-keyed Hard Gates per DSP (Peek / Overwrite)

Status: **PASSED on the unit 2026-11-22** (user: "It all seems good"; Mic passed later, on GK11, 2026-11-24). Built 2026-11-22. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --tag GK6`
-> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY6_TEST_GK6.hxf`, MD5
`482b7b3ec3e16c6729f2a2df3085bc36` (log `build/build_gk6.log`). Code: `floor/stage_bus_peek.py`.
All build checks pass (below), plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests;
`--gate-key --tag GK5` still gives build 5's MD5. Decoded from the packed file against build 5: Entries 1, 3,
4, 6.. identical; Entry 0 only the tag digit (2 bytes) + header checksum; Entry 5 exactly the three type
words; Entry 2 = build 5's stream + 40 words before FINAL_INIT (the two code blocks, the two registry
rows); the disassembly reads back as the wrappers; the simulator passes on the packed file too.
One finding in the build: stock zero-fills `0xe41de..0xe729a` (a tag-1 block over heap b's area); the R2
words lie in it, as the kernel's own R2 data does, and later blocks win. The check allows only that.

Tag `GK6`. Builds on build 5 (= build 3 + tag, passed on the
unit). Replaces build 4's design, which failed to boot ([GATE_KEY_TEST4.md](GATE_KEY_TEST4.md)).

## The problem (as before)

A stock mono bus read copies the bus's 16 samples **and zeroes the bus**. A stock write **adds** into it.
In build 3 the first DI-keyed gate on a DSP empties bus 8, so a second keyed gate on that DSP hears
silence.

## The idea

Two new primitives, each a 3-instruction wrapper around the stock bus code (on chip, 48-bit, like every
stock audio primitive and the NAM kernel):

| Primitive | Id (unused) | Code | Effect |
|---|---|---|---|
| **Peek** | `0x12e` (record `0x200090`) | `CALL read; B1 = B2; JUMP write` | read the bus into the block's buffer (bus emptied), then add that buffer back onto the empty bus. The block gets the guitar; the bus still holds it for the next one |
| **Overwrite** | `0x100` (record `0x2000d8`) | `B2 = scratch; CALL read; JUMP write` | drain the bus into a 16-word scratch, then add this cycle's guitar onto the empty bus: the bus holds exactly this cycle's guitar |

`read` = stock `0x8d93b`, `write` = stock `0x8dc1f`: the same code build 3 already runs. The
wrappers only call it, they change none of it. The write's `RTS` returns straight to the dispatcher.

**The graphs keep build 3's shapes exactly.** Only three member type ids change:

| Graph | Member | Build 3 | Build 6 |
|---|---|---|---|
| DSP0 system `0x600000` | 144 (write bus 8 from the guitar) | `0x25e6` write | `0x100` Overwrite |
| DSP1 system `0x600001` | 244 (write bus 8 from link ch 29) | `0x25e6` write | `0x100` Overwrite |
| Hard Gate Mono `0x6000e0` | 2 (read bus 8 into the key buffer, enabled by Key) | `0x2618` read | `0x12e` Peek |

No new members, no drains, no write-back member, no read-before-write. Build 4's suspected cause
(read-before-write in one composite) is absent. The new rows copy the stock rows' init and control
functions (they set the state word to the bus number; the read's init also clears the mono buses on
setup, as in build 3) and sizes (DM 1, PM 0), so the members' own records stay as they are. FX Send, the
Send jacks and every other bus user keep the stock `0x2618` / `0x25e6`.

**Bonus:** in build 3, with no DI-keyed gate on a DSP, the writer keeps adding into bus 8 and nothing
empties it. Overwrite ends that.

## Why on chip, not DDR2 (the earlier idea)

All 202 stock primitives with audio-style process code run it on chip. The 80 whose "process" address is
in DDR2 are a different kind (C functions with other record fields, not called like an audio primitive).
So audio code in DDR2 has no precedent. On chip, the wrappers use the same mechanism as NAM (registry row
→ our code), which works on the unit.

Room (after the NAM kernel, `nam_floor5` layout, normal words):

| What | Where | Words |
|---|---|---|
| Peek code (PM `0xe5444..0xe5446`) | R1 `0xe7e66..0xe7e6c` (free `0xe7e64..0xe7e6c`, right below the kernel's code) | 6 of 8 |
| Overwrite code (PM `0xe44cc..0xe44ce`) | R2 `0xe6732..0xe6738` (free `0xe6730..0xe674a`) | 6 |
| Overwrite scratch | R2 `0xe6738..0xe6748` | 16 (R2: 22 of 26) |

Each DSP has its own copy (same Entry 2), so each DSP's Overwrite has its own scratch.

## Simulated already (ssim, the stock read/write code from the stock file, draft wrappers)

`floor/sim_bus_peek_draft.py`, all PASS:
- 3 cycles of a random guitar block: after Overwrite, bus 8 = exactly that cycle's block.
- 3 Peek gates in a row each cycle: each key buffer = the guitar, and the bus is unchanged after each.
- Writes go only to bus 8, the block's own buffer or the scratch, and the stock MODE1 save words.
- 50 cycles of Overwrite with no reader: the bus stays one block (no build-up).
- A state word past the bus count (12): no write at all (the stock check returns first).
- About 79 instructions per call (the stock read or write alone is about 40), per 16-sample block.

## Build (on approval)

`build_floor2.py <stock> --phones-menu --gate-key --bus-peek --tag GK6` →
`Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY6_TEST_GK6.hxf`. A new stage `floor/stage_bus_peek.py`
runs after build 3's gate-key stage.

## Checks in the build

- **Stock first:** the registry rows of `0x12e`, `0x100`, `0x2618`, `0x25e6` are the stock ones; the 24
  instructions at `0x8d93b` and `0x8dc1f` are the stock ones (the wrappers depend on them); no composite
  uses `0x12e` or `0x100`; the three members have build 3's type ids.
- **Room:** our six words of code and 16 of scratch on each side overlap no LDR block in the image
  (PM blocks converted to normal words), lie inside the kernel's free list (recomputed from the kernel's
  layout, so a kernel change breaks the build instead of overlapping), and lie outside heaps a/b at their
  current bounds.
- **Only what's intended changed:** Entry 5 differs from build 5 only in the three type words; Entry 2
  differs only by the new LDR blocks (code, the two registry rows); Entry 0 only by the tag text.
- **Simulator on the built file:** the sim above, with the PM and DM taken from the output Entry 2
  (not the hand-assembled code).
- Entry 2 within its partition; KernelCheck, l6ia_verify, guard and IR-title tests;
  `--gate-key --tag GK5` still gives build 5's MD5 `be03b3ac…`.

## Risk

| | |
|---|---|
| ARM | none (Entry 0: the tag text only) |
| DSP | new code is 6 instructions calling stock code; the mechanism (registry row → our code) is NAM's. The ids are unused in stock and on hxtra's list. Nothing in the DSP code or the ARM image refers to `0x2618`/`0x25e6` other than the registry (searched), so nothing should treat the new ids differently |
| Likely failure modes | the second gate's key silent or the key doubled (the sim is wrong about the hardware); worst case a DSP hang (silence or boot failure) |
| Recovery | reinstall build 5; footswitches 6 + 12 at power-on, stock 3.80.0 |

Overall: **low**, lower than build 4 (no graph shape changes).

## On the unit (after flashing)

Headphones low. "Opens on playing, closes on hiss" as in the earlier tests.

1. Boots; boot screen grey "GK6"; presets as before on both paths.
2. Regression: one Hard Gate, Key DI, after a high-gain amp, on path 1 and on path 2: as build 3/5.
3. **Two keyed gates on one path:** Gate A (Key DI, Threshold very low so it's always open) → amp →
   Gate B (Key DI, normal Threshold). Play: sound comes through. Stop: B closes on the hiss. Swap which
   gate has the normal Threshold. Path 1, then path 2.
4. **Three keyed gates** on one DSP, two of them on parallel lanes (path 1A/1B split): each as in step 3.
5. A Self gate between two DI gates: the Self one as stock, the DI ones as in step 3.
6. A single DI gate: does it open earlier or stay open longer than build 5? (It shouldn't.)
7. Switch one gate Self → DI while playing: no loud burst or stuck-open gate.
8. FX Send/Return block and the Send jacks, USB playback, FX loops, headphones options: as before.
9. Save, power-cycle; older presets load as Self.
10. Mic on path 2 when you have one.

Before installing other firmware: Headphones Monitor back to 1..3.
