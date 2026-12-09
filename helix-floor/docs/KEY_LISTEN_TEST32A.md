# Test builds 32A / 32B / 32C: bisect of GK32's boot failure

Status: **32A boots, 32B boots, 32C does NOT boot (owner, 2026-12-02). Cause: the DSP part (Entry 2 ListenOut / row 0x105, or Blob 0's five members).** GK32 ([KEY_LISTEN_TEST32.md](KEY_LISTEN_TEST32.md)) does not boot (owner,
2026-12-02). Its three independent parts are split into three builds, each = GK31 + one part. GK32 changed nothing
else (offline diff: Entries 0, 2, 4, 5), so the part that won't boot on its own is the cause (or, if all three boot,
it is a combination: then pairs).

Command (from `floor/`): `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters --key-listen
--key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table --assign-guard
--clear-listen --listen-all-panels --listen-warn --listen-out --listen-route --route-part=<part> --tag GK32<L>`
(flag in `build_floor2.py`, `stage_listen_route.py --part`).

| Build | Part | File (`build/`) | MD5 | Log |
|---|---|---|---|---|
| GK32A | `arm`: hook R only (main program) | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32A_TEST_GK32A.hxf` | `554cc90db0cac666f2197d3b24e4bd95` | `build_gk32a.log` |
| GK32B | `db`: the new HD2_AppDSP1 parameter (Entry 4 + blob 2's map) | `..._GATEKEY32B_TEST_GK32B.hxf` | `2f00c1bc7ed241290966d3c5511629bd` | `build_gk32b.log` |
| GK32C | `dsp`: the DSP code + Blob 0 (ListenOut at the five output reads) | `..._GATEKEY32C_TEST_GK32C.hxf` | `bf6c98c494f2155ba6117aebff2fa77f` | `build_gk32c.log` |

What each holds (all on GK31):
- **32A**: hook R on the 10 ms tick (after hook K): every ~0.5 s the settings get, the settings lock, the
  HD2_AppDSP1 model calls and parameter enumeration. Its name index is the placeholder, which no parameter has, so it
  never sends anything. Tests the main-program calls alone.
- **32B**: HD2_AppDSP1 gets `keyListenOutput` (58th parameter, slot 55) and blob 2's map writes it to pid 2 of the
  four output reads, which are still the stock reads (their control ignores pid 2). No hook R, no DSP code change.
- **32C**: Entry 2 ListenOut code / row 0x105 (own init / control, 2 DM words) and Blob 0 (members 123 / 145 / 167 /
  182 -> 0x105, those and 238 2 DM words). Nothing writes pid 2, so the four reads do the stock read only; the phones
  work as in GK31.

Checks: every build check passes for all three (KernelCheck, `ALL OK`, every guard test). Offline diff against GK31:
32A Entry 0 only; 32B Entries 4, 5 (blob 2 only) and Entry 0 only in the tag text (+ CRC); 32C Entries 2, 5 (Blob 0,
DSP1 composite) and the tag. 32B: 862 of 862 blobs round-trip.

## On the unit

Each one alone, from GK31; boot check only, plus a short play:
1. Install, power on. Does it boot to the grey "GK32A" (B, C) tag and play a preset on phones, 1/4" and XLR?
2. (32C only, if it boots) Listen On on a Hard Gate: the phones get the key as in GK31; 1/4" / XLR normal.
3. Back to GK31 before the next one (or straight to the next build).

| Result | Means | Next |
|---|---|---|
| 32A doesn't boot / freezes, B and C boot | hook R's calls (the model API from the tick, or the lock) | fix hook R (e.g. send through the I/O store path instead) |
| 32B doesn't boot, A and C boot | HD2_AppDSP1's 58th parameter or the map change | rework the parameter (e.g. reuse a stock slot) |
| 32C doesn't boot, A and B boot | the DSP code / Blob 0 change (ListenOut, its init / control, DM words) | split 32C further (row vs. members) |
| all three boot | only the combination fails (e.g. hook R sending the value) | pair builds |

Seen 2026-12-02 (owner's video, entering update mode to flash 32A, after the failed GK32): main screen blue with
dark vertical stripes and one white square moving around; scribble strips still showing "SPDIFR" and "Mute". Not
seen before. The bootloader / update mode is never changed by any build, so this is its own screen; the scribble
strips keep whatever was last drawn on them. Harmless if the update completes and 32A boots.
2026-12-04 (owner): with stock 3.80 installed, update mode still shows the stripes and square (stock before our
builds did not). So it is not our firmware code; state kept on the unit (global settings, eMMC records) or hardware.
Globals are reset by every flash anyway (owner), so a globals reset is no test.
Lead (2026-12-04, static reading of stock 3.80 Entry 0): the scribble-strip names (GtrLo, SPDIFR, ...) exist only
in Line 6's factory test code (`./src/test/sq.c`, `./src/test/bon.c`, "POD HD2 BON TESTING", ~0x2807f000..0x28080800).
At boot the app asks the front-panel MCU for a 32-bit mask (0x2810c0c8, messages 0x80c2 / 0x80d0 / 0x8228), stores
it at 0x282c574c, and 0x28114c64 turns its low bits into a mode (bit 1 -> 0x2807fec4, bit 2 -> 0x28080614 (BON),
bit 4 -> 0x2810d388, bit 6 -> 0x2810ef38; switch at 0x28115a74). Higher bits are the stock reset combos (0x100 Reset
Globals, 0x110, 0x600, 0x700, 0xe00, 0xc0f00, 0x4000, 0x10000; 0x28114acc). So stripes + square + those names look
like a factory test mode chosen from the panel's report, independent of the installed firmware. Unproven which bit,
and whether update mode via the Updater's restart (no footswitches) shows it too.

Also useful: how GK32 failed (stuck on the logo, a "-33" or other error, screen up but no sound, or a freeze later).

Risk: each one carries one GK32 part, so one of them likely won't boot, which is the point. Recovery: **GK31**
(footswitches 6 + 12 at power-on if it won't boot, then the Line 6 Updater). Before installing other firmware:
Headphones Monitor back to 1..3.
2026-12-04 (owner): the stripes and square appear only when booting into update mode with footswitches 6 + 12; an
update mode started by the Updater's restart is clean. Fits the lead: the footswitch path at power-on (front-panel
report) picks the test screen. Flashing still works from it, so cosmetic so far; use the Updater / flasher restart
when the unit boots, 6 + 12 only for recovery.
