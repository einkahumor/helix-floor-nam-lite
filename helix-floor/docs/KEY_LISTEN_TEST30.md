# Test build 30: recurring "Key Listen On" warning (hook K)

Status: **PASSED on the unit 2026-12-01** (owner: "All pass": steps 1..7). Now the reference / recovery build.
Built 2026-11-29: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --clear-listen --listen-all-panels --listen-warn --tag GK30` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY30_TEST_GK30.hxf`, MD5 `baa8593a34f45fb0851c73c4594f8e4e`
(log `build/build_gk30.log`). Code: `floor/listen_warn_arm.py`, test `floor/test_listen_warn.py`.

Why: owner, 2026-11-29: instead of elaborate graphics to show Key Listen is active, flash a text warning in the same
place and style as the "Key Listen Off" message: not fast flashing, but recurring; on for as long as that message,
coming back periodically.

## How it works

- The UI's input-poll loop (`0x2808b8c0`) reads the switches (the Action press comes from there), sends a class-3
  "tick" event, and sleeps 10 ms, over and over. The stock message box counts its time down on that tick
  (`0x280cc74c`, registered at boot by `0x280ce260` through one pointer, `0x280ce554`).
- Hook K replaces that one pointer. Every pass it runs the stock countdown first (unchanged), then counts passes.
  Every **500 passes (about 5 s)**, if no message is on screen, it checks the blocks with the same read-only calls
  Clear Listen uses. If any block's Listen is On: the stock message **"Key Listen On"** for 1 s, the way "Key Listen
  Off" shows. If another message is on screen, it waits for it to go and tries again on the next pass, so it never
  covers or cuts another message.
- It only reads Listen and shows a message: it never changes a value. Clear Listen (hook J) shares the same scan
  code; hook J's bytes are unchanged from GK29.

## What changed from build 29 (GK29)

Only the main program (Entry 0, ARM): the pointer at `0x280ce554` (`0x280cc74d` -> `0x1001f805`), hook K (256 B at
`0x1001f804`, its pass counter at `0x1001f8f0`) and the tag digits (`0x280c422e..f`, `0x28114f62..3`). Nothing else.

## Checks (offline)

- Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, every guard
  test, Listen table, assignments guard, Clear Listen 24 cases, warning 14 cases).
- `test_listen_warn.py` (Thumb interpreter): the stock tick runs once per pass with the caller's arguments; below 500
  passes nothing else; at 500 with a message showing nothing (retried next pass); otherwise one scan (A = -2, path
  ends never read, own Listen index per model): one "Key Listen On" for 1000 ms at the first block with Listen On,
  none if nothing listens; the counter restarts; no set ever; registers and stack restored; 8-byte-aligned calls.
  Mutations (period, message counter address, text, time, tick address, path-end skip) each make it fail.
- Offline diff against GK29: only Entry 0, as listed above. seg0 +256 B after the existing cave; 1,788 bytes of cave
  left. Model blobs as before (861 of 862; blob 2 and 863 as known).

## On the unit

Headphones on; guitar in **Guitar In**. Scratch preset with two Hard Gates.

1. Boots, grey "GK30". Wait 15 s: **no** warning (nothing listening). Switches, knobs, screens as before.
2. Gate 1 Listen On. Within about 5 s: **"Key Listen On"** for about a second, the same box and style as "Key Listen
   Off"; then again about every 5 s.
3. While it is showing: turn a knob, press a footswitch, open ACTION. Does everything respond as usual? (Report
   anything the box blocks or delays.)
4. Clear Listen (ACTION, page 2): "Key Listen Off" shows in full (not cut by the warning); then no more warnings.
5. Listen On again, then Off with the knob: the warnings stop (at most one more within 5 s).
6. Leave it listening a minute on different screens (home, block edit, tuner, a menu): note any screen where the
   box looks wrong or covers something important.
7. Regression: Clear Listen everywhere (GK29), exclusive Listen, save with Listen On -> loads Off.

| Result | Means | Next |
|---|---|---|
| 1..7 as described | the warning works | tune the interval / time if wanted, then the eraser picture |
| 2 no warning | the tick doesn't reach hook K, or the scan finds nothing there | GK29; report |
| 3 input blocked or sluggish while it shows | the box takes input focus, or the scan is slow | GK29; report which control |
| 6 looks wrong on a screen | skip that screen in a later build | report the screen |
| Freeze or reboot (at boot or later) | hook K | GK29 (footswitches 6 + 12 at power-on if it won't boot) |

Risk: **medium.** Hook K runs about every 10 ms from boot, in the UI's input task; a fault there would show at boot
or within seconds. It adds a counter and a comparison per pass, and every ~5 s one read-only scan of the blocks
through the same calls Clear Listen uses (passed in GK29). Recovery: **GK29** (footswitches 6 + 12 at power-on if
needed). Before installing other firmware: Headphones Monitor back to 1..3.
