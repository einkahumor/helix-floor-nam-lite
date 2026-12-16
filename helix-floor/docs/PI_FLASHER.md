# Command-line flasher (Pi): design (2026-12-04)

Status (2026-12-06): **steps 0..8 PASSED**. Step 8: GK32K over GK32K from the Pi (`pi.local`, Pi 5,
Debian 12, Python 3.11) in **17.7 min** (Mac 38.3, Updater ~43), unit back and answering (section "Step 8" below).
Status (2026-12-04): **steps 0..7 PASSED** on this Mac: our flasher installed stock over stock (step 6) and
GK32K over stock (step 7), each matching the plan message for message; step 8 (the Pi) is next. Earlier status
line, kept for the record: **offline steps 0..2 PASSED 2026-12-04** (below). No USB code yet (`transport.py`, `cli` not written);
nothing has talked to the unit. The CLAUDE.md rule "never flash or talk to the unit; the owner installs" stands:
the owner runs every step below that touches the unit, until the owner confirms new wording.

## Offline results (2026-12-04)

Code in `helix-floor/flasher/`: `frames.py` (frame codec), `hxf_plan.py` (check the .hxf, build the plan),
`session.py` (the session engine, on an abstract link), `sim.py` (a simulated unit, virtual clock),
`capture.py` (reads the recordings), `replay_test.py` (the tests). Run from `helix-floor/`:
`../.venv/bin/python flasher/replay_test.py frames|plan|session ...` (see its docstring).

| Step | Result |
|---|---|
| 1 frames | all 2,276,249 recorded frames (4 flashes, 2 boots) decode and re-encode byte-for-byte |
| 0 plan | stock, GK32K (normal), GK32K (update mode), GK32J: every host message from the first setup command to the restart command equals the plan from the respective .hxf (5,597 / 5,739 / 5,739 / 5,739 messages, 0 differences). The only recorded message after the restart is the Updater reconnecting (version query). |
| 2 session | against a simulated unit answering with each recording's own replies: the flash completes; the unit receives exactly the plan's messages; no violation of the Updater's frame rules (sequence numbers, running offsets, 512-byte windows, acknowledgement within 50 ms, keepalive within 1.2 s); every part cut 496 / 16 like the Updater; bare acknowledgements for 99.3% of replies (the Updater 98.5%), never merged. Probe = version query only, then close. **Stop rules**, each with an injected fault: a wrong entry-query answer stops before `aa000005` (nothing written); a non-zero part acknowledgement stops with no more data sent; a unit that goes silent stops after 5 s with no more data; a setup answer 4 bytes too long stops at once. All four recordings PASS. |

What the unit replied was identical in all four flashes (except the version answer's byte 2, `00` or `05`), so
`session.py` requires exact replies.

Frame rules learned for step 2 (the Updater's behaviour, from the recordings): each side's `arg` = the number it
announced in the opening exchange (host `0x1000`, unit `0x0200`) + data bytes received, 16 bits; the opening frame
is seq 0 and the next is seq 2; data goes in 512-byte windows (496 + 16) and the next window waits until the
unit's `arg` covers the previous one; every unit reply is acknowledged with a bare cmd `0x08` frame a few ms later;
a cmd `0x10` keepalive after ~1 s without sending (both sides, every second, while the unit is busy).

Limits: the simulated unit is built from these recordings; it shows the engine does what the Updater did and
stops when told to, not that the real unit accepts it. That proof starts at step 3, on the unit.

Goal (owner, 2026-12-03/04): flash the Floor without tethering the laptop for 45 minutes, from a Raspberry Pi
that stays connected to the unit; later the Pi editor can call it. The owner wants the whole Pi project modular:
the flasher is an optional part people can leave out.

Basis: the decoded Line 6 Updater sequence in [USB_CAPTURE.md](USB_CAPTURE.md) ("Decoded: the flash sequence"),
from complete recordings of GK32J, GK32K (normal and update mode) and stock.

## Rules for the flasher

1. **Send only what the Updater sends**: the fixed commands, and entries, parts and sums computed from the .hxf.
   No other commands, no "improvements". Anything the recordings don't show is not sent.
2. **Never the bootloader**: the flasher refuses any .hxf whose L6IA has an entry of type 1 (boot image) or any
   type other than 2, 3, 6, or an entry count other than 16. (The Floor's has none.)
3. **Stop on anything unexpected**: a reply that differs from the recorded shape, a non-zero part acknowledgement,
   a timeout, a lost device. Never retry a part on its own guess. Report where it stopped.
4. **Check the file first**: L6IA integrity as `tools/l6ia_verify.py` does (entry sums, CRCs), the .hxf's own MD5
   field, and the build log's MD5 for our builds. Refuse a file that fails.
5. **Ask before writing**: print file, MD5, build tag, what's on the unit now (version reply), and the recovery
   path; continue only on an explicit yes (later: the owner's agreed rule for asking).
6. **Recovery is always the Line 6 Updater**: footswitches 6 + 12 at power-on, then the Updater in Offline Mode.
   The flasher never touches anything that would take that away (rule 2).
7. Headphones Monitor back to 1..3 before installing other firmware (unchanged project rule; the flasher reminds).
   From the Pi, `pi_run.sh flash` does it itself, and Key Listen Output back to Phones too ("Settings before a
   flash" below); the flash protocol (rule 1) is unchanged.

## Step 3: the read-only probe (owner runs it)

Written 2026-12-04: `transport.py` (pyusb 1.2.1 in the project venv, libusb from Homebrew on this Mac; claims only
interface 0, never resets or reconfigures the unit) and `cli.py` (`check`, `plan`, `probe`; `flash` refuses until
steps 3..5 pass). Checked offline: `check` refuses a truncated file and a file with one flipped byte inside an
entry; `probe` refuses while HX Edit or the Line 6 Updater runs, and does nothing without a typed yes.

What `probe` sends: the opening frame, the version query, an acknowledgement of the reply, the close frame: the
same as the Updater's first contact in every recording. Nothing is written. Risk: very low. If it stops halfway
the unit may keep the channel open until a power-cycle.

1. Quit HX Edit and the Line 6 Updater.
2. (Optional, to compare with the Updater) start a recording: `scripts/capture_flash.sh probe`.
3. From `helix-floor/`: `../.venv/bin/python flasher/cli.py probe`, then type `yes`.
4. Expected: `OK: the unit answered as recorded: model P21`. The unit's screen and sound unaffected.
5. Stop the recording (Ctrl-C) if one runs. Tell Claude the result; the frame log is in
   `captures/flasher-<date>-<time>-probe.log`.

**Run 1 (owner, 2026-12-04 17:25): no answer.** Recording `20261204-172427_probe.pcapng` and the frame log agree:
our opening frame (`0c0000280110ef03 00000002 21000100 00100000`, byte-identical to the Updater's) was delivered
(write completed), the unit sent nothing for 5 s, the probe stopped as designed and released the interface. No
other frame was sent. No control requests either side (the Updater's `CLEAR_FEATURE(ENDPOINT_HALT)` on `0x81` in
the recordings comes after it closes a channel, not before opening). First guess (a channel left open by the Updater)
was wrong: **run 2 (17:29, after a power-cycle) gave the same result.** Also from the kernel log: at 17:16
Claude's pyusb device listing was refused by macOS ("exclusive access by Line 6 Updater"); nothing was sent then.

**Cause found (Claude's bug):** the opening frame was *not* byte-identical. The raw capture shows the Updater's
bytes 12..15 as `00 01 00 21`; the probe sent `21 00 01 00`. The constant `OPEN_ARG` had been typed from a decoded
printout with the bytes reversed, and the simulated unit didn't check the opening frame's bytes, so step 2 passed
anyway. The unit ignored a frame it didn't recognise (the safe behaviour). Fixed: `OPEN_ARG = 0x21000100`; the
simulated unit now rejects any opening frame that differs from the Updater's, and step 2 now requires the probe's
frames to be **byte-identical to the Updater's first contact** (boot recording: open, version query,
acknowledgement, close; it also caught that the probe closed without acknowledging the reply first, fixed). All
four recordings pass again.

**Run 3 (owner, 2026-12-04 17:31): PASSED.** With the fix, the unit answered the opening frame and the version
query exactly as in the recordings (`P21`, byte 2 = `00`), within 2 ms. The probe's four frames were
byte-identical to the Updater's first contact. Recording `20261204-173147_probe.pcapng`, log
`flasher-20261204-173152-probe.log`.

One gap the recording showed: the probe let go of the interface without reading the unit's answer to the close
(the Updater reads it). Fixed after run 3: `close()` now reads that answer (up to 2 s), and `open()` first reads
and discards anything left from an earlier session for up to 2 s (as the Updater's early reads do); checked in
the simulator with a left-over close answer, and step 2 passes again on all four recordings. The next run on the
unit will show it (the log should say one left-over frame was discarded).

| Result | Means | Next |
|---|---|---|
| OK, P21 | the link and frames work on the unit | step 4 (`probe --setup`, to be written) |
| no answer to the opening frame | the unit ignores our opening (a channel left open by the Updater, if the theory holds) | power-cycle the unit; probe again |
| `can't claim the unit's interface 0` | another program holds the unit (macOS: HX Edit, the Updater, or the MIDI server) | quit them; report the message |
| STOPPED: unexpected answer / no answer | the unit answered differently from the recordings | report the log; power-cycle the unit |

## Step 4: the setup probe (owner runs it)

Written 2026-12-04: `session.setup_probe()` and `cli.py probe --setup`. It does what the Updater does up to the
three setup commands: the first contact (open, version, close), then the second session (open, the two opening
exchanges `000003000100000003` / `01000000020000000000`, then `aa000001`, `aa000003`, `aa000002`), each answer
required to equal the recorded one, then close (acknowledging the last answer and reading the unit's close answer).
Checked offline: against the simulated unit with each recording's answers, all four PASS; without a typed yes it
doesn't start.

Risk: **low, not zero.** Nothing is written, but the meaning of the three setup commands is unknown, and no
recording shows the Updater closing right after them (it always continued to "Gathering Information"). The unit
may show an update screen. Recovery: a power-cycle; if the unit doesn't boot normally, footswitches 6 + 12 and the
Line 6 Updater with a known-good build.

1. Quit HX Edit and the Line 6 Updater. (Optional) start a recording: `scripts/capture_flash.sh setup`.
2. From `helix-floor/`: `../.venv/bin/python flasher/cli.py probe --setup`, then type `yes`.
3. Watch the unit's screen during and after; note anything unusual.
4. Expected: `OK: ... all three setup commands as recorded`, the three answers listed, `channel closed`.
   The log should also say a left-over frame from run 3 was discarded (the close answer the old probe didn't read).
5. Then power-cycle the unit once and check it boots and plays normally. Report the result and what the screen did.

**Run 1 (owner, 2026-12-04 17:35): every answer as recorded, clean close; the unit's screen then showed "Update
failed, please reboot and try again!" at once** (owner). Log `flasher-20261204-173505-setup.log`, recording
`20261204-173451_probe.pcapng`. Findings:
- The left-over close answer from step-3 run 3 was read and discarded first (`08000018ef030110 0003 0002`), as
  designed.
- The version answer had **byte 2 = `05`** (step-3 run 3: `00`; the GK32J flash after its failed attempt: `05`).
  The only thing between run 3 and this run was that unread close answer, so byte 2 may mean "the previous
  session didn't end cleanly" (a guess).
- All setup answers matched; `aa000002` took ~80 ms. Then our close, answered by the unit.
- **The setup commands start an update on the unit**: closing after them makes the unit report a failed update.
  So `aa000001/3/2` amount to "begin update" (which of the three does it isn't known). No firmware data was sent.
  Consequence for the flasher: any stop after the setup commands leaves this screen until a reboot (expected,
  safe; the stop rules already say power-cycle). Step 5 (entry queries, then close) will end the same way.
- After a normal power-cycle the unit **booted and played normally** (owner, 2026-12-04). **Step 4 PASSED.**

| Result | Means | Next |
|---|---|---|
| OK, clean close, unit normal after the power-cycle | the setup commands are harmless on their own | step 5 (`probe --gather`, to be written) |
| OK, but the screen changed (e.g. an update screen) | the setup commands put the unit into an update state | report what it showed; power-cycle |
| STOPPED: unexpected answer | the unit answered differently from every recording | report the log; power-cycle |
| unit doesn't boot normally after the power-cycle | something changed | footswitches 6 + 12, Line 6 Updater with GK32K / stock; report |

## Step 5: the gather probe (owner runs it)

Written 2026-12-04: `session.gather_probe()` and `cli.py probe --gather <file.hxf>` (the file only supplies the
expected entry types; any of the four checked files gives the same 2, 3, 6...). As step 4, then the 16 entry
queries `aa000004 0..15` with keepalives while the unit works (~4 min, the longest ~2 min for entry 15), each
answer required to equal the recorded one, then close **before `aa000005`** (nothing written). Prints each wait.
Checked offline: all four recordings PASS (messages, clean close, no entry begun); without a typed yes it doesn't
start.

Risk: **low-medium.** Nothing is sent that writes, but what the unit does during the long waits is not known (it
might only check its stored entries, or prepare them). Supporting evidence that it's harmless: recording 5 (the
Updater got to `aa000005` and the laptop was unplugged) left the unit booting normally. Expect "Update failed,
please reboot" at the end, as in step 4. Recovery if the unit then doesn't boot normally: footswitches 6 + 12 and
the Line 6 Updater with stock or GK32K.

1. Quit HX Edit and the Line 6 Updater. (Optional) start a recording: `scripts/capture_flash.sh gather`.
2. From `helix-floor/`:
   `../.venv/bin/python flasher/cli.py probe --gather ~/Code/Helix_Floor_v3.80.0_0x7d01f5efb.hxf`, type `yes`.
3. Leave the laptop connected ~5 min; watch the screen (the Updater shows "Gathering Information" on the unit).
4. Expected: `OK: all 16 entry queries answered as recorded`, the waits, `channel closed`.
5. Power-cycle the unit and check it boots and plays normally. Report the result, the waits and the screen.

**Run 1 (owner, 2026-12-04 18:05): every answer as recorded, clean close** (log
`flasher-20261204-180506-gather.log`, recording `20261204-180452_probe.pcapng`). Version answer byte 2 back to
`00` (the previous session, step 4, had closed cleanly: fits the byte-2 guess). All 16 entry queries answered
exactly as recorded, with the same waits as the Updater's stock flash to within ~0.4 s, except entry 4 (1.9 s vs
2.3) and entry 5 (29.1 s vs 33.9): entry 0 5.2, 1 5.2, 2 1.2, 3 0.1, 4 1.9, 5 29.1, 6 0.0, 7 0.1, 8 0.1, 9 24.4,
10 0.0, 11 5.6, 12 0.1, 13 0.0, 14 13.2, 15 123.9; total 210 s. Closed before `aa000005`. The screen then showed "Update failed, please
reboot and try again!" (as step 4); after a power-cycle the unit **booted normally** (owner). **Step 5 PASSED**:
the whole read-only part of the Updater's sequence is reproduced and leaves nothing behind.

| Result | Means | Next |
|---|---|---|
| OK, unit normal after the power-cycle | the whole read-only part of the Updater's sequence is reproduced and harmless | step 6: a real flash of the build already on the unit (needs the `flash` command and the owner's go-ahead) |
| STOPPED at an entry query | the unit answered differently | report the log; power-cycle |
| unit doesn't boot normally | the queries change something | recovery as above; report |

## Step 6: the first real flash (owner runs it)

Written 2026-12-04: `cli.py flash <file.hxf>`. It:
- refuses while HX Edit or the Updater runs, a file that fails any check (sums, CRCs, entry types, count), and a
  file that is neither stock nor named by a build log's MD5;
- prints file, MD5, build, size, time (~45 min), the Headphones Monitor reminder and the recovery path, and
  starts only when the owner types the **first 6 characters of the file's MD5**;
- keeps the Mac awake (`caffeinate`) while it runs (a closed lid still sleeps: keep it open);
- runs the Updater's sequence (first contact, setup, 16 entry queries, every entry, restart), printing each entry
  and a progress line every 15 s, logging frame headers to `captures/flasher-<date>-<time>-flash.log`;
- on a stop, says where and whether writing had started (then: update mode + the Updater; else: power-cycle);
- after the restart, waits up to 3 min for the unit to drop off USB and come back, then asks its version.
Checked offline (all four recordings): the flash as the command runs it completes, with progress; a stop during
writing reports the step and that writing had started; the refusals work (wrong MD5 typed, no input, a damaged
file).

Plan: **re-flash the build already on the unit (stock)**, so a failure can't be blamed on the firmware, and
record it to compare with the Updater's stock flash (recording 8).

1. Unit on stock, powered on normally. Quit HX Edit and the Line 6 Updater. Keep the Updater installed: it is
   the fallback.
2. Start a recording: `scripts/capture_flash.sh flash-stock`.
3. From `helix-floor/`: `../.venv/bin/python flasher/cli.py flash ~/Code/Helix_Floor_v3.80.0_0x7d01f5efb.hxf`,
   type `805caa`. Keep the laptop open and connected until it prints `OK: the unit is back`.
4. Stop the recording; check the unit boots and plays normally. Report the output.

**Run 1 (owner, 2026-12-04 18:16, stock over stock): STOPPED at `entry 15 begin`; the unit then booted
normally (owner).** Log `flasher-20261204-181621-flash.log`, recording `20261204-181551_flash-stock.pcapng`.
- Everything up to it matched: first contact, setup, the 16 entry queries, then **entries 0..14 written and
  every part and entry end acknowledged as expected** (23.7 min to entry 15).
- `aa000005` for entry 15 (54 MB): the unit sent keepalives every second (busy, not dead) but no answer within
  the flasher's **30 s** timeout, so it stopped (no more frames) and released the interface at 1,453 s.
- Cause (Claude's bug): the Updater's recordings show the unit takes **~61 s** to answer entry 15's begin
  (entries 5 / 9 / 14: 17 / 12 / 6.5 s; it scales with the entry's size, so it is probably erasing). The timeout
  had been set without measuring that wait, and the simulated unit answered begins at once, so step 2 missed it.
- Fixed: begin / end / query timeouts 900 s (the unit's keepalives still catch a dead unit within 5 s); the
  simulated unit now replays the Updater's recorded wait for every entry query, begin and end (a full simulated
  flash now takes ~9 min of simulated time); step 2 checks every timeout is at least 3x the longest recorded
  wait; with the old 30 s it now stops at `entry 15 begin` exactly as on the unit. All four recordings PASS.
- **Unit state:** entries 0..14 hold freshly written stock (the same as before); entry 15 had been told to begin,
  and the unit had been working on it for 30 s when the flasher let go, so entry 15 (54 MB of data) may be
  partly erased even though the unit boots. **Re-flash before relying on the unit** (the fixed flasher, i.e.
  step 6 run 2, or the Line 6 Updater).

**Run 2 (owner, 2026-12-04 19:07, stock over stock, fixed timeouts): PASSED.** Every step answered as expected,
entry 15's begin answered after the unit's long wait, the restart sent at 53.3 min; the unit dropped off USB, came
back and answered the version check. Log `flasher-20261204-190737-flash.log`, recording
`20261204-190713_flash-stock2.pcapng`. Independent check on the recording: `replay_test.py plan` on it gives
**5,597 messages, 0 differences** from the plan (the same check the Updater's recordings pass); frames: data
358,905 out, bare acknowledgements 5,575, keepalives 348, no merged (0x0c) frames. This also repaired entry 15
after run 1.

Speed: 0.54 s per part against the Updater's 0.40 (entries took 49.8 min against 37.0; whole flash 53 min against
~41). The unit takes ~9-10 ms per 512-byte window for both; the Updater keeps a USB read posted and sees the
unit's acknowledgement within ~1 ms, the flasher posts its read only after its writes and pays the macOS libusb
per-call overhead three times per window (~4.5 ms extra per window, ~12 min per flash). Fix if wanted: a reader
thread that keeps a read posted (behaviour on the wire unchanged). Not a correctness issue.

**Done 2026-12-04:** `transport.py` now keeps a read posted in a background thread and queues what arrives (as
the Updater). New offline test `flasher/link_test.py`: a stand-in USB device drives the simulated unit in real
time through the real `UsbLink`: the probe works (and discards a left-over frame), entries 0..3 (219 parts) go
through with exact messages and no rule violations at ~1 ms host overhead per 512-byte window, the thread stops on
close, and a lost device is reported. `replay_test.py session` still passes. Not yet measured on the unit: expect
the next flash to take about as long as the Updater (~41 min).

| Result | Means | Next |
|---|---|---|
| OK, back, plays normally | our flasher installed firmware | step 7: a different known-good build (e.g. GK32K) |
| STOPPED, writing had not started | as steps 4/5 | power-cycle; report the log |
| STOPPED, writing had started | the unit's firmware is incomplete | footswitches 6 + 12, Line 6 Updater, stock; report the log |
| done, but the unit doesn't come back / doesn't boot | the restart or the written firmware | footswitches 6 + 12, Updater; report |

## Step 8: the Pi (set up 2026-12-06; the owner runs the flash)

The Pi `pi.local` (Pi 5, Debian 12 bookworm, aarch64, Python 3.11) stays plugged into the Floor. Layout
there as on the Mac: `~/helix-floor-nam-lite/helix-floor/{flasher,floor/upstream.py,build/*.log}`,
`~/helix-floor-nam-lite/tools/{hxf,l6ia}.py`, venv `~/helix-floor-nam-lite/.venv` (pyusb 1.2.1, numpy).

- **USB access:** the existing udev rules (`70-line6-hx.rules`, `99-line6-helix.rules`, from ToneRelay) give group
  `plugdev` access to 0e41 devices; the owner's user is in `plugdev`. No new rule, no root for the flasher.
- **What else uses the unit there:** ToneRelay's `hxbridge-usb` service holds interface 0 (usbfs) all the time;
  PiPedal (`pipedald`, process `ppdl_main`) streams audio through the unit. The flasher refuses while either is
  on: `cli.blockers_running()` checks the ToneRelay / TonePush / HXU process names, any driver bound to
  interface 0 (`transport.interface_holder()`, sysfs), and any RUNNING stream on the HELIX sound card
  (`/proc/asound`). Every Mac flash ran with the unit's audio idle, so the Pi does the same.
- **Never detach:** the transport no longer detaches a kernel driver on Linux; anything bound to interface 0 is
  another program, and the flasher stops before sending a byte (`LinkError`, "nothing was sent").
- **`flasher/pi_run.sh <cli args>`** (on the Pi, run by the owner): stops the services that are on
  (`hxbridge-usb`, `pipedald`; `sudo -n`), runs the command detached from the SSH session (`setsid nohup`), so
  closing the laptop doesn't stop a flash, shows its output (Ctrl-C stops only the watching;
  `pi_run.sh --watch` follows it again), then starts the services again. Output: `captures/pi-run-*.out`,
  frame log `captures/flasher-*.log` as on the Mac. Stopping `hxbridge-usb` leaves `hxbridge-http` running
  (it only Wants the USB service).
- **`flasher/pi_sync.sh [build/<file>.hxf ...]`** (on the Mac): copies the flasher, `floor/upstream.py`, the two
  tools files and the build logs; firmware files only when named, into the Pi's `build/`. Never recordings.
- **No USB recording** on the Pi (no dumpcap / usbmon set up): the flasher's frame log is the record.
- **Offline checks (2026-12-06):** Mac: `replay_test.py session` and `link_test.py` (with a recording and the new
  no-recording mode) PASS. Pi: `link_test.py` (no-recording mode: probe through the reader thread, lost device)
  PASS; `blockers_running()` reports `hxbridge-usb` and the streaming audio while they run; `pi_run.sh` dry run
  with the offline `check` command and `PI_RUN_SERVICES=""` works, `--watch` too.
- **First Pi probe (2026-12-06), STOPPED safely:** version answer byte 2 = `02` (Mac: `00` / `05`); 4 left-over
  keepalives from the unit on ToneRelay's channels were discarded first (they stay open on the unit after
  `hxbridge-usb` stops). Byte 2 now accepts any value (`session.VERSION_VARIABLE`); the rest must match.
- **Second Pi probe (2026-12-06) PASSED** (byte 2 = `02`). Its log showed two things the Mac never had: the unit
  keeps sending keepalives on ToneRelay's left-open channels (`0x03f0 -> 0x1002`, `0x03ed -> 0x1080`, and
  `0x03ef -> 0x1001` before our open), and one USB read carried four frames. The session stopped on any
  foreign frame and decoded only the first frame of a read, so a flash could have stopped mid-write. Fixed
  before any Pi flash: `frames.split()` splits packed reads; `Session._recv()` ignores other channels (logged
  once each). New test in `replay_test.py session` (`Noisy` link: foreign keepalives every 0.7 s, alone or
  packed, plus the unit's frames packed): stock and GK32K flashes complete, messages exact, no violations.
- **Step 8 PASSED 2026-12-06**: GK32K over GK32K, 17.7 min (twice as fast as the Mac: Linux libusb), every step
  answered as expected, unit back. The owner started it over SSH; `pi_run.sh` stopped and restarted
  `hxbridge-usb` and `pipedald`.
- **Recovery** as before: footswitches 6 + 12, the Line 6 Updater on the Mac in Offline Mode (USB cable moved
  from the Pi to the Mac).

Owner's commands (step 8): copy GK32K to the Pi, then on the Pi a probe, then the flash:

```bash
cd ~/Code/helix-floor-nam-lite/helix-floor && flasher/pi_sync.sh build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32K_TEST_GK32K.hxf
ssh -t user@pi.local 'cd helix-floor-nam-lite/helix-floor && flasher/pi_run.sh probe --yes'
ssh -t user@pi.local 'cd helix-floor-nam-lite/helix-floor && flasher/pi_run.sh flash build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32K_TEST_GK32K.hxf --md5 a5d8aa'
```

## Settings before a flash (Pi, 2026-12-16)

Owner, 2026-12-16: "make the flasher on the Pi change Phones Listen setting to 1-3 and possibly other settings that
I've been asked to verify before every flash"; approved the same day. The two settings only our builds give extra
values to:

| Setting | Id | Stock | Ours | Before a flash |
|---|---|---|---|---|
| Headphones Monitor (`phonesSelect`) | 158 | 1 Multi, 2 1/4", 3 XLR | 4..7 + Return 3/4, 8..11 + Digital In | 4..11 -> the stock value with the same main output (Multi / 1/4" / XLR); Return 3/4 or Digital In alone and anything else outside 1..3 -> 1 |
| Key Listen Output | 120 | unused, default 1 | 1 Phones .. 4 | anything but 1 -> 1 (Phones) |

- **`flasher/pi_settings.py`**, run by `pi_run.sh` before `flash` with the Pi's services already stopped: reads
  both through Fretwire's tool on the Pi (`~/fretwire/target/release/fretwire setting-get` / `setting-set`, the
  setting messages HX Edit sends, op 24 / 25), writes only what is outside the stock values, reads them back,
  waits 5 s so the unit stores them, and logs old -> new (set them again on the new build if wanted). A value that
  isn't a whole number (stock's own on / off for 120) or a setting the unit doesn't have is left alone.
- **Stops the flash** (nothing flashed) when a write doesn't read back, or Fretwire's tool is missing. A unit that
  doesn't answer in normal mode (not connected, or already in update mode) is flashed without it. For a recovery
  flash of a unit **already in update mode**, start it with `PI_RUN_SETTINGS=0` so no other program talks to it.
- **After a good flash** it reads both again (`--check --after`, writes nothing): the log shows what the new
  firmware reads, which also shows the reset was stored.
- `flasher/pi_run.sh settings [--check]`: only this step (with the services stopped and started again).
- HX Edit needs no step on the Pi: the unit's one USB port is the Pi's then (owner, 2026-12-16).
- **Checks (2026-12-16):** `flasher/settings_test.py` (a stand-in for Fretwire's tool: every Headphones Monitor
  value, Key Listen Output, `--check`, no setting 120, an on / off 120, a write that doesn't take, a unit not in
  normal mode, no tool): 27 cases PASS on the Mac and the Pi. `pi_run.sh flash` on the Pi with the stand-in and a
  missing file: resets then goes on to the flasher (which refused: PiPedal streaming, nothing sent); a write that
  doesn't take: "nothing was flashed"; no unit in normal mode: goes on. Live, read-only: `pi_run.sh settings
  --check` on HGT1: 158 = 1 (Multi), 120 = 1 (Phones), both stock, nothing written. **Not yet live: a write.**

## Parts (each its own module, so it can be reused or left out)

| Part | Does | Talks to the unit? |
|---|---|---|
| `hxf_plan` | reads the .hxf (`tools/hxf.py`, `tools/l6ia.py`), checks it (rules 2, 4), and builds the **plan**: the ordered list of commands and parts (entry starts with words / h1 / h2, 16 KiB parts with index, Fletcher sums, word count, byte-swapped data) | no |
| `frames` | encodes / decodes the frames (length, channel ids, sequence, cmd byte, running offset), per Fretwire's `docs/protocol.md` | no |
| `transport` | USB: find `0e41:4248`, claim interface 0 (bulk `0x01` / `0x81`), send / receive frames with timeouts | yes |
| `session` | the state machine: open, version query, setup (`aa000001/3/2`), entry queries (`aa000004`), per entry `aa000005` / `aa000006` / parts / `aa000009`, restart (`aa00000a 01`); flow control; stop rules | yes |
| `cli` | `check <hxf>` (offline), `plan <hxf>` (offline, prints entries and part counts), `probe` (read-only), `flash <hxf>` (asks first) | via `session` |
| `replay_test` | offline test: runs `hxf_plan` + `frames` against the recordings and compares | no |

Language: **Python with pyusb (libusb)** first. The existing .hxf / L6IA tools are Python, the Pi runs it as is,
and the offline tests can reuse them directly. The modules map one-to-one onto crates if it later moves onto
Fretwire's or TonePush's Rust transport (the Updater uses the same frame format as their editors).

Where it runs: first on this Mac with the owner at the unit (macOS: the MIDI server can hold the device, the
cause of the Updater's "transfer never starts"; the flasher must report that clearly). Then the Pi (Linux: the
audio and MIDI interfaces belong to the kernel's USB-audio driver; interface 0 is free; needs a udev rule).

## Test plan (each step only after the previous one passes)

| Step | What | Touches the unit | Passes when |
|---|---|---|---|
| 0 | `replay_test` on the plan: every command and part header from the plan equals the recorded ones, for recordings 1, 4, 7, 8 (with their .hxf) | no | 0 differences: **PASSED 2026-12-04** |
| 1 | `replay_test` on frames: decode every recorded frame and re-encode it byte-for-byte, including the running offsets | no | all frames round-trip: **PASSED 2026-12-04** |
| 2 | `replay_test` on the session: drive the state machine with the recorded replies as the "device" and check what it sends against the Updater's rules (frame-for-frame identity isn't possible: the Updater's frame cuts and acknowledgements depend on the unit's timing) | no | messages identical, no rule violations, stop rules work: **PASSED 2026-12-04** |
| 3 | `probe` on the unit (owner runs): open, version query, close. Nothing else | yes, read-only | replies match the recordings: **PASSED 2026-12-04** (run 3) |
| 4 | `probe --setup`: add `aa000001/3/2`, then close | yes | replies match; unit unaffected: **PASSED 2026-12-04** (the unit shows "Update failed" until a reboot, then boots normally) |
| 5 | `probe --gather`: add the 16 `aa000004` queries, then close **before `aa000005`** | yes | replies and waits match; unit boots normally: **PASSED 2026-12-04**. (Recording 5: an unplug right after `aa000005` left the unit fine, and the Updater then reported the last update as failed.) |
| 6 | `flash` of the build **already on the unit** (same file), owner present, the Updater on the laptop ready | yes, writes | completes, restarts, boots; recording of the run matches the Updater's: **PASSED 2026-12-04** (run 2; run 1 stopped on a too-short timeout) |
| 7 | `flash` of a different known-good build (e.g. GK31 / stock) | yes, writes | as 6: **PASSED 2026-12-04**: stock -> GK32K in 38.3 min (the Updater: ~43 min for GK32K), with the reader thread; the unit booted GK32K (splash screen and Global Settings show the tag); recording = plan, 5,739 messages, 0 differences (`20261204-201118_flash-gk32k.pcapng`, `flasher-20261204-201137-flash.log`). A probe before it (with the reader thread) also passed; its version answer had byte 2 = `05` although the previous session had closed cleanly, so the "unclean session" guess for that byte is doubtful (accepted either way). |
| 8 | the same from the Pi: GK32K (on the unit) over itself, via `flasher/pi_run.sh` | yes | as 6: **PASSED 2026-12-06**: all 5,739 steps answered as expected, 17.7 min, unit back and answering (model P21), boots and plays normally on GK32K (owner); no frames on other channels arrived during the run (9 left-over keepalives discarded before the open); services restarted after (`captures/pi-run-20261206-114829.out`, frame log `flasher-20261206-114834-flash.log` on the Pi) |

Record steps 3..7 with `capture_flash.sh` too, and compare with the Updater's recordings.

## Open questions (to settle before step 6)

- **`aa000001`, `aa000003`, `aa000002`**: what they do (short setup exchanges; replies `01040404`, a 52-byte table,
  a 28-byte answer). Sent as recorded; meaning only matters if a reply ever differs.
- **The 44- and 76-byte replies**: the other fields (the 76-byte table's `0x2710` / `0x1388` look like timeouts in
  ms; if so the flasher should use them).
- **Flow control**: when the next frame may go (the unit's 16-byte acknowledgements and the running offset); the
  Updater's frame sizes vary with the unit's pacing. Fretwire's notes on the `arg` offset apply.
- **What failure looks like**: every recording succeeded. A non-zero part acknowledgement or a failed `aa000009`
  has never been seen; the flasher treats anything but the recorded success as a stop (rule 3).
- **What the 16 entry queries do on the unit** (waits scale with entry size, ~0.4 MB/s). Step 5 shows whether
  running them and stopping is harmless.
- **The version reply's byte 0x12** (`05` once, otherwise `00`).

## Later

- The "never flash" rule in CLAUDE.md: proposed wording (not yet confirmed by the owner) "Claude may start a flash
  only after the owner says yes in chat to that specific build (file and MD5), unless the owner has said not to ask
  for a given session."
- The Pi editor calls `flash` as an optional module; a failed boot shows as the unit not coming back after the
  restart (update mode has the same USB ID, so the flasher asks the unit, e.g. the version reply, rather than
  relying on the ID).
