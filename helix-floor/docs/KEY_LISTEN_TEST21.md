# Test build 21: Key Listen load guard on the stored images (hook E)

Status: **PASSED on the unit 2026-11-26.** Owner: an older preset saved with Listen On loads with Listen **Off**;
GK20's save tests, editing without saving, and other presets all as expected. Copy / paste (not part of this
hook): **a block copied with Listen On is pasted with Listen On**, so paste needs its own guard (next build).

Built 2026-11-25. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --tag GK21` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY21_TEST_GK21.hxf`, MD5 `9a0a9c43c2d4e1fe6223ca12cc5d2952`
(log `build/build_gk21.log`). Code: `floor/flow_guard_arm.py` (`load=True`), test `floor/test_flow_guard.py`.

Why: GK20 (hook D) stores every preset with Listen Off, but presets saved On before GK20 (GK14..GK19) still load
On. Wanted: a preset can never *load* with Listen On either.

## Trace (offline, 2026-11-25)

Correction: `0x28137dc0` (named "load side" in [KEY_LISTEN_TEST19.md](KEY_LISTEN_TEST19.md)) takes no buffer; it is
part of the save's set-up in `0x280fbea0`. The real load:

- `0x280fde28` takes a stored flow value: the raw image (`da 16 a9`, data at +4) or the older msgpack form, which it
  unpacks into `0x281dd46c` first. Either way it calls `0x28137f30(core, flag, image, 0x16a9)`.
- `0x28137f30` hands the image to the whole-flow reader `0x28146c14`, then `0x2813b43c` reads the same image.
- `0x28137f30` has three callers, all with a 0x16a9-byte image in RAM: `0x280fde28` and twice `0x280fe4e0` (an image
  built at `0x281dbdc0`; reached from `0x28106d8c`).

## What changed from build 20 (GK20)

Only the main program (Entry 0, ARM): one more hook. Hooks A..D unchanged (D's code byte for byte as in GK20).

| Hook | Site | Covers | What it does |
|---|---|---|---|
| E | `0x28137f68` (`mov r2, r7; mov r1, r8; mov r0, r6; bl 0x28146c14`) | every flow image HelixCore loads: stored presets (raw and older msgpack form) and `0x280fe4e0`'s built image | **before** the reader: in each of the 20 blocks of type 6 that is a Hard Gate Mono (preset id 122) with 9+ values, value 8 (Key Listen) = 0; then the stock call |

10 bytes rewritten at the site (stock bytes checked; nothing branches into it; the reader writes r3 before reading it),
88 bytes of new code right after hook D in the seg0 cave (D + E = 176 B). Only the image being loaded changes.

Expected: every preset loads with Listen Off, including ones saved On on GK14..GK19.
Possible: if `0x280fe4e0`'s path (or something else using `0x28137f30`) runs during normal editing, Listen could turn
Off at that moment (the safe direction). Note when it happens if you see it.

Checks: the Thumb interpreter runs hook E from the patched site through the cave to a stub of `0x28146c14`
(`test_flow_guard.py`, 27 cases, now each for D, D built with E, and E): the reader is called once, with r0..r2 as
stock, and sees the image with Listen Off in exactly the matching gates; nothing else in or around the image
changes; r0 comes back; r4..r11 and sp restored. Mutation check: a wrong reader address, item size, image length,
or walking after the reader instead of before fails it. Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, ALL OK, guard / IR-title
tests: save 42, load 54, flow 27; model_blob 861 of 862 as known). The first build attempt stopped in stage_main
(a Python dict merge in `apply`); fixed, the hook code didn't change.

Offline vs GK20: only Entry 0 differs. By address: seg0 only grows (+88 B, hook E at `0x1001f3bc` right after
hook D, which keeps its address and bytes); the main program differs only in the tag digit (`0x280c422f`,
`0x28114f63`) and the 10-byte site (`0x28137f68`: `4ff2bd30c1f201008047` = `movw r0; movt r0; blx r0`). Hooks D and
E and both sites read back from the built file as built.

## On the unit

Headphones on; guitar in **Guitar In**.

1. Boots, grey "GK21". Listen works as before.
2. **The deciding test:** load an older preset saved with Listen On on GK14..GK19, if you still have one: Listen
   **Off**? If none is left: you can't make a new one (GK20 / GK21 save Off), so skip; steps 3..5 still matter.
3. GK20's tests again: scratch preset, Listen On, Save; still On right after; load another, come back: Off; other
   knobs (Key, Low Cut, High Cut) as saved.
4. Listen On on a block, then move around without saving: select blocks, move / copy / paste, switch paths,
   snapshots, menus, undo. Note anything that turns Listen Off by itself.
5. Presets without a Hard Gate and with Listen Off load and play as before; preset changes are as fast as before.

| Result | Means | Next |
|---|---|---|
| Old preset loads Off, nothing else changes | presets can neither be stored nor loaded with Listen On | the planned features (exclusive Listen first) |
| Old preset still loads On | it loads another way | trace; or accept (GK20 already stores Off) |
| Listen turns Off while editing (step 4) | something else loads through `0x28137f30` | note what; decide if acceptable |
| Other knobs wrong after load | wrong offset | GK20 |
| Freeze on preset load / at boot | hook E | GK20 |

Risk: **medium**: new code on every preset load (the boot loads one, so a fault would show at boot); only Hard Gate
Mono's value 8 in the image can change. Tested in the interpreter, not on hardware. Recovery: **GK20** (or GK16),
footswitches 6 + 12 at power-on if needed. Before installing other firmware: Headphones Monitor back to 1..3.
