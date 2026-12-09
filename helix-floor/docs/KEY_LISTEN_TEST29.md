# Test build 29: Clear Listen on every Action panel

Status: **PASSED on the unit 2026-11-29** (owner: "All pass": steps 1..6, so GK28's fix works too). Now the reference / recovery build. Built 2026-11-29: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --clear-listen --listen-all-panels --tag GK29` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY29_TEST_GK29.hxf`, MD5 `88f2f08fc19a810e86743e8e27518fdc`
(log `build/build_gk29.log`). Code: `floor/clear_listen_arm.py` (`apply_all_panels`). Builds on GK28
([KEY_LISTEN_TEST28.md](KEY_LISTEN_TEST28.md)): the Clear Listen fix is included.

Why: owner, 2026-11-29: Clear Listen only appears when ACTION is opened on a processing block (effect, amp, FX
loop...), not on an empty position, split / mix or path Input / Output. "Preferably it should always be there like
Clear All Blocks is."

## What changed from build 28 (GK28)

Only 2 bytes of the main program (plus the tag digit). The Action panel's draw gives those positions 1 page
(`0x280acbdc`: `movs r0, #1; movs r1, #0; mov r2, r0`) and a processing block 2 (`0x280ace9c`: `movs r0, #2;
movs r1, #1; mov r2, r0`); both continue at the same place. The 1-page entry now reads exactly like the 2-page one,
so **every Action panel has page 2**, and Clear Listen is always page 2, slot 3.

On those positions page 2's stock items look and behave as stock already draws them for non-blocks: Factory
Default and Save User Default **greyed out** (stock's own disabled pictures), and pressing them does nothing (stock
refuses them for empty / I/O / split / merge; the panel stays open), like the empty slots 4..6.

## Checks (offline)

- Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, every guard
  test, Listen table, assignments guard, Clear Listen 24 cases).
- The build checks the 6 stock bytes, that the 2-page entry is byte-for-byte what is written, and that it continues
  at `0x280acbe2`. Only the start of the 6 bytes is a branch target (4 branches, scanned in the whole program).
- Offline diff against GK28: only Entry 0; in it `0x280acbdc` / `0x280acbde` (1 -> 2, 0 -> 1) and the tag digit
  (`0x280c422f`, `0x28114f63`). Cave and every hook unchanged. Model blobs as before (861 of 862; blob 2 and 863 as known).

## On the unit

Headphones on; guitar in **Guitar In**. Scratch preset with a Hard Gate, other blocks, an empty position, and a split
(path A / B) if you like.

1. Boots, grey "GK29".
2. **GK28's fix:** gate Listen On, ACTION on another block, page 2, Clear / Listen: Off.
3. **Empty position:** select it, ACTION. Page 1 as before; go right: page 2 with Factory Default and User Default
   greyed, Clear / Listen in slot 3. Gate Listen On first, press Clear Listen: Off, panel closes.
4. The same on **path Input**, **path Output**, and **split / mix**.
5. On those, press the greyed Factory Default / User Default: nothing happens, the panel stays open. Nothing about
   the input / output / split changes.
6. Regression: on a normal block, Factory Default and Save User Default still work; page 1 everywhere as before.

| Result | Means | Next |
|---|---|---|
| 2..6 as described | Clear Listen is everywhere | the eraser picture, then Listen graphics |
| 3 / 4 page 2 shows something odd (not greyed, wrong pictures) | stock draws those items differently there | GK28; report what you see |
| 5 a greyed item does something | stock doesn't refuse it there | GK28; report which item and position |
| Freeze on going right / a press | the page change | GK28 |

Risk: **low.** Two bytes in the panel's draw; everything they lead to is stock code already used for processing
blocks, plus stock's own non-block handling of page 2. Recovery: **GK28** if it passed, else **GK26**
(footswitches 6 + 12 at power-on if needed). Before installing other firmware: Headphones Monitor back to 1..3.
