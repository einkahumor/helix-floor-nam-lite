# Test build 32: Key Listen Output routing (Listen on 1/4", XLR or Digital)

Status: **FAILED on the unit 2026-12-02: does not boot** (owner: "GK32 fails to boot"; recovered to GK31). Bisect: GK32A / 32B / 32C, [KEY_LISTEN_TEST32A.md](KEY_LISTEN_TEST32A.md). Built 2026-12-02: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --clear-listen --listen-all-panels --listen-warn --listen-out --listen-route --tag GK32` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32_TEST_GK32.hxf`, MD5 `5c14e9155dc6062467d9a62637bb7ef1`
(log `build/build_gk32.log`). Code: `floor/stage_listen_route.py` (DSP, model database), `floor/listen_route_arm.py`
(main program), test `floor/test_listen_route_arm.py`. Builds on GK31 ([KEY_LISTEN_TEST31.md](KEY_LISTEN_TEST31.md),
passed). Research: [KEY_LISTEN_OUTPUT.md](KEY_LISTEN_OUTPUT.md).

Why: GK31 made the Global Setting "Key Listen Output" (Phones, 1/4", XLR, Digital) but nothing read it. GK32 makes it
route: with 1/4", XLR or Digital, Listen also plays on that output.

**The phones always play Listen**, whatever the setting (as since GK14). The setting adds one output; Phones
(the default) adds none. Listen can only reach a live output when both: a block's Listen is On (edit-screen knob
only; presets, snapshots, footswitches and pastes can't turn it On), and Key Listen Output is set to that output.

## How it works

- **DSP1**: each output's bus read (1/4" member 123, XLR 145, Digital 167 / 182) becomes "ListenOut": the stock read,
  then where a block is listening, both channels = the key, **only if Key Listen Output names this output**. The key
  then goes through the output's Global EQ and volume, as the normal signal does. The phones' read (238) does
  this always, and is still the only one that resets the listen bus. Still 245 members (nothing appended).
- A listening block on DSP0's path reaches the outputs one 16-sample block later (0.3 ms); irrelevant.
- **The setting reaches DSP1** as a new HD2_AppDSP1 parameter, `keyListenOutput` (slot 55, int 1..4, default 1 =
  Phones), whose map writes it to those four reads. The main program copies ID 74 (the Global Setting) into it about
  every **0.5 s** (hook R, chained on GK30's 10 ms UI tick after hook K), only when they differ, through the same
  calls and lock the stock Ins/Outs settings use. So a change takes effect within about half a second, also after
  boot.

## What changed from build 31 (GK31)

- Entry 2 (DSP code): the code in key_listen's range (`0x8ea06..0x8ea66`): ListenWrite unchanged; ListenRead ->
  ListenOut (process, control, init; 96 of 96 instructions); row `0x200598` (0x105): our init / control, 2 DM words.
- Entry 5: Blob 0, DSP1 members 123, 145, 167, 182 stock stereo read -> 0x105, and those four plus 238 get 2 DM
  words (+5 of DSP1's 31 spare). Blob 2 (HD2_AppDSP1): slot 55 input + four writers (pid 2 of 123 / 145 / 167 / 182),
  init records; the blob is now in the stock layout (round-trips; 862 of 862 blobs do).
- Entry 4: HD2_AppDSP1 parameter `keyListenOutput` (+2 strings).
- Entry 0: hook R (236 B at `0x1001f9d0`, 1,348 B of cave left), the tick literal `0x280ce554` -> hook R (which calls
  hook K first), the tag digits.

## Checks (offline)

- Every build check passes. New: the SHARC simulator on the built Entry 2, **658 cases** (each output read x every
  Listen Output value x flag patterns; the phones' read and its hand-over of DSP0's key; two blocks in a row with
  ListenWrite; control and init up to the stock functions); hook R in the Thumb interpreter, **23 cases** (pass
  counter, settings get outside the lock, one lock / unlock around the model calls, send only on a difference,
  1 for values outside 1..4, nothing sent with no model / no parameter / an error). Deliberate breakages of the DSP
  code were all caught (one more changes nothing reachable).
- Offline diff against GK31: Entries 0, 2, 4, 5 only; in DSP1's graph exactly the five members above.

## On the unit

You need to hear the **main outputs** separately from the phones (the phones always play Listen): e.g. a monitor or
interface on the 1/4" outs, another on the XLR outs (or swap one cable between them). Digital only if you have a
S/PDIF / AES receiver; otherwise skip step 5.

1. Boots, grey "GK32". Play a preset: phones, 1/4" and XLR sound as before (no Listen On anywhere).
2. Key Listen Output = **Phones**. Listen On on a Hard Gate (Key DI or Self): phones = the key; **1/4" and XLR
   normal**. Listen Off.
3. Set **1/4"**, wait a second. Listen On: phones and **1/4" = the key**, XLR normal. The "Key Listen On"
   warning shows as before. Listen Off: 1/4" back to normal at once.
4. Set **XLR**: same, XLR = the key, 1/4" normal.
5. (If possible) **Digital**: S/PDIF / AES = the key, 1/4" and XLR normal.
6. With Listen On and the setting on XLR, turn the setting to **Phones**: within about half a second XLR is back to
   normal (phones keep the key). Then **Clear Listen**: everything normal.
7. Setting on XLR, power-cycle, play the preset: XLR normal (Listen boots Off). Listen On: XLR = the key (the
   setting reached the DSP after boot). Listen Off.
8. Setting on 1/4", Listen On, then change **Headphones Monitor** (it rebuilds DSP1's output settings): 1/4" still
   the key afterwards. Listen Off; Headphones Monitor back.
9. A gate on the **other path** (other DSP): steps 3 / 4 work the same with it.
10. Regression: exclusive Listen, Clear Listen, the warning, Headphones Monitor's values, Volume knob, Global EQ.

| Result | Means | Next |
|---|---|---|
| 1..10 as described | routing works | done; then the code-space build |
| Boot fails / "-33" / no sound anywhere | DSP1 rejects the changed reads (DM words or the new parameter) | GK31; report |
| No sound on 1/4" / XLR at all (with Listen Off) | the ListenOut read itself | GK31; report |
| The setting changes nothing (outputs never get the key) | the value doesn't reach the reads (hook R's calls, the parameter, or the control path) | GK31; report which steps |
| Key on an output with the setting on Phones, or on the wrong output | the value mapping | **GK31 at once**; report |
| Step 7 or 8 loses the routing | the value isn't re-sent after boot / rebuild | report (safe direction) |
| Freeze (UI) | hook R's calls (lock) | GK31 (footswitches 6 + 12 at power-on if it won't boot) |

Risk: **medium-high.** First change to DSP1's main-output reads: every output's first member now runs our code
(the stock read first, unchanged). A fault there can silence or garble the mains, or keep DSP1 from starting. The
main-program part calls stock settings / model functions from the UI tick every 0.5 s under the settings lock (as
the stock settings code does); a fault there could freeze the UI. Recovery: **GK31** (footswitches 6 + 12 at
power-on if needed). Before installing other firmware: Headphones Monitor back to 1..3.
