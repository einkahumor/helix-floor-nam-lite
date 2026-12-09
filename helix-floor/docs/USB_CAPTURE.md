# Recording the Line 6 Updater's USB traffic (2026-12-03)

Goal: decode how the Line 6 Updater flashes the Helix, then a command-line flasher (`pyusb`, e.g. on a Raspberry
Pi). Owner, 2026-12-03: record on this Mac (skip the Radxa X2L, [RADXA_FLASH.md](RADXA_FLASH.md)); record several
flashes.

This Mac: Apple Silicon, macOS 27.2.1; USB capture interfaces `XHC0`, `XHC1`, `XHC3` (down by default); Wireshark
installed (`dumpcap`); the capture devices are root-only, so the script uses `sudo` (the owner types the password).
The Helix: vendor `0x0e41`, product `0x4248` (normal mode), USB 2 high speed (480 Mb/s).

## How

`helix-floor/scripts/capture_flash.sh <label>`: quit HX Edit; run it in Terminal; **open** the Updater only after it
says "Recording" (so the Updater's first contact with the unit is recorded too, owner 2026-12-03), then flash; quit the Updater before stopping, so its last contact is recorded too; Ctrl-C after the unit is back. It listens on every XHC interface (passive, sends nothing), then takes
them down again. Files: `helix-floor/captures/<date>-<time>_<label>.pcapng` (each holds a full firmware image:
Line 6 data, never shared or committed; git ignores `captures/` and `*.pcapng`).

## Recordings wanted

| # | Label | What | Why |
|---|---|---|---|
| 1 | `gk32i` | the GK32I flash | first recording; check it holds the data before relying on the method |
| 2 | `<next build's tag>` | the next build flashed, whichever it is (owner 2026-12-04: no GK31 flash just for this) | a second, different file: protocol vs. data; same 16 item waits or not |
| 3 | `updatemode` | footswitches 6 + 12 at power-on, then a normal power-on | the update-mode USB identity and the normal boot |

## Recording 1: `20261203-234739_gk32j.pcapng` (GK32J flash, 2026-12-03, good)

Owner: recording started before the Updater was opened, the Updater quit before stopping. One failed attempt just
before (the Updater's transfer never started, as has happened before at random) was discarded on the owner's word.
- 47.5 min, 1.33 M packets, all on the Helix (location `0x00100000`, device 1, high speed). Endpoints: bulk OUT
  `0x01` (98.9 MB), bulk IN `0x81` (3.2 MB), interrupt IN `0x85` (all the time, 2..8 bytes), control: only 3
  requests (6 s, 20 s, at the end).
- The first ~4 min carry almost nothing; then a steady ~2.4 MB/min to the end. Those 4 min are the unit's
  **"Gathering Information about the Update"** screen (owner). Decoded:
  - Messages both ways start with a length word and `0110ef03` (host -> unit) / `ef030110` (unit -> host), then a
    sequence counter; requests carry a command word, e.g. `aa0000NN`.
  - 5 s and 22 s: two short sessions (open, a version query; the second continues).
  - 23..250 s: the Updater asks about **16 items** in turn (`aa000004 <i>`, i = 0..15). For each, the unit answers
    "busy" once a second (16-byte replies) until a 44-byte answer (`... 00008003 06 ... 04`) comes, then the next
    item. The waits vary a lot: mostly under 1 s, but item 5 ~36 s, item 9 ~26 s, item 14 ~14 s, item 15 **~130 s** (corrected 2026-12-04;
    the same on GK32K, recording 4).
    So the time is the unit working (likely checking or erasing flash areas), not USB traffic; the Updater only
    polls.
  - 250 s: `aa000005` with 16 bytes, 12 of which are the L6IA header's bytes `00060008 e3eeecdf 9774e40e` (from offset 0x2a,
    byte-swapped; meaning not yet known); the unit
    answers a 76-byte table; then `aa000006` (start) and the block stream at 253 s.
- OUT is pairs of messages, each with a **16-byte header** (length word, `0110ef03`, a counter, `0004`, a stream
  word): a **512-byte** message (496 data bytes) and a **32-byte** one (16 data bytes): 512 data bytes per pair
  (181,192 pairs, plus a few shorter tails). The unit answers each pair with a 16-byte acknowledgement.
  (Corrected 2026-12-04: earlier read as a 32-byte header + a 512-byte block.)
- The blocks are the **unpacked L6IA image** (the .hxf's zlib `data` chunk, 92,780,232 bytes ≈ 181,211 x 512),
  sent **as little-endian 32-bit words** (byte-swapped): 4 sampled blocks found at consecutive offsets 512 apart.
  So the Updater unpacks the .hxf itself; the unit never sees the zlib data.
- macOS's kernel log (`log show`, process kernel, "HELIX") fills in what the recording lacks:
  - 23:32:33 and 23:34:05 (the **failed attempt**): `Line 6 Updater: failed to open HELIX@00100000: provider is
    already opened for exclusive access by ... MIDIServer`. So the "transfer never starts" fault is likely macOS's
    MIDI server holding the unit; worth checking the log the next time it happens.
  - 23:47:18 connection lost, 23:47:29 enumerated again as `0x0e41/4248` (a power-cycle ~20 s before recording 1
    started). The owner doesn't remember whether that was into update mode; if it was, update mode has the same
    USB ID as normal mode.
  - 00:36:15: enumerated again (`0x0e41/4248`), ~20 s after the Updater quit and the recording stopped. (Recording 4
    shows the reboot follows the Updater's `aa00000a` within seconds; here the owner likely quit before it came back.)
- Prior art to read before decoding: `~/Code/hxtra/tools/` (`hx_dfu_reboot.py`, `hx_ctl.py`; Stomp work).

## Recording 2: `20261204-113317_boot-normal.pcapng` (normal power-on + Updater, 2026-12-04)

Owner: unit off, recording on, normal power-on, Updater opened, unit selected, cancelled at the file choice.
(An earlier try at 11:31 was discarded on the owner's word.)
- The power-on **enumeration is recorded** this time (the descriptor reads at 0 s). Kernel log: `enumerated
  0x0e41/4248/0200 (HELIX / 1) at 480 Mbps`.
- Descriptors: one configuration, 6 interfaces:
  - **0: vendor-specific (0xff), bulk OUT `0x01` / IN `0x81`, 512 bytes**: the Updater's interface (the flash
    used only these, plus `0x85`'s background traffic).
  - 1..3: USB audio (control; streaming OUT `0x03` and IN `0x83`, 224 bytes).
  - 4: MIDI streaming, bulk `0x04` / `0x84`. (macOS's MIDI server holds the device; see the failed attempt above.)
  - 5: HID (usage page 1, usage 6, a "keyboard"), interrupt IN `0x85`, 8 bytes: the steady background traffic.
- The Updater's first messages at 10.6 s are the same as the flash's at 5 s: the open (`...00010021...`, answered
  `...00010001 0002...`), the version query (`aa`-less, `...00100000 01000500 01000000 05000000`), answered 48 bytes
  (the flash's answer differed in one byte: `05` there, `00` here, at offset 0x12), then one 16-byte exchange.
  Then the Updater stays connected and idle until cancelled (~33 s).

## Recording 3: `20261204-113656_boot-update.pcapng` (update-mode power-on + Updater, 2026-12-04)

Owner: footswitches 6 + 12 at power-on, Updater opened, unit selected, cancelled at the file choice.
- **On USB, update mode looks exactly like normal mode**: same `0x0e41/4248/0200`, and every descriptor read
  (device, configuration, all strings) is identical to recording 2's, line for line.
- The Updater's first messages and the unit's answers are byte-for-byte the same as recording 2's (the version answer
  also has `00` at offset 0x12; only the flash recording had `05` there).
- So a flasher (or a script watching for a failed boot) **can't tell update mode from a booted unit by its USB ID**.
  Open: whether some later query does (e.g. the item queries `aa000004`); none was sent here.

## Recording 4: `20261204-114241_gk32k-normal.pcapng` (GK32K flash, normal mode, 2026-12-04)

Owner: normal mode; recording on before the Updater; Updater quit after the unit had booted, then the recording
stopped. Planned pair: the same file flashed again from update mode (recording 5) to compare modes.
- 43.8 min; 181,194 data pairs from 244 s to 2,542 s.
- **The 16 item waits are the same as GK32J's within ~1 s** (item 5 34 s, 9 24 s, 14 13 s, 15 124 s): fixed work
  on the unit, not dependent on the file.
- `aa000005`'s 16 bytes differ from GK32J's (`...43000600 fcd00345 badb85e0` here): file-specific, from the L6IA
  header. The unit's 76-byte answer starts the same.
- **The end, decoded** (times from the start):
  1. 2,541.7 s: the last data. (Corrected 2026-12-04, from recording 7: `aa000007` is not a trailer. It starts
     each **part** of the image, **5,671 times per flash**, with an index and a 32-bit checksum-like word; the
     last part here happens to be short.)
  2. 2,541.8 s: `aa000009`; the unit answers "busy" once a second for ~26 s (likely a final check or commit).
  3. 2,568.3 s: `aa00000a 01`, answered at once. **3.5 s later the unit drops off USB** (kernel log 12:26:03.8,
     "hardware connection lost"): the reboot.
  4. 2,607.7 s (36 s later): enumerated again, same `0x0e41/4248`, same descriptors; the Updater reconnects at once
     (open + version query, as at the start); then the owner quit it.
- The version answer's byte 0x12 is `00` here (GK32J's flash had `05`; both boot recordings `00`).
- After the recording: 12:27:42 the unit dropped off again (the owner's power-cycle for the next run).

## Recording 5: `20261204-122957_gk32k-update.pcapng` (GK32K from update mode, **stopped before the transfer**)

Owner: footswitches 6 + 12 at power-on, flash started; the owner had to leave and took the laptop (USB unplugged).
- Complete up to the identifier: enumeration (12:30:19, same `0x0e41/4248`), open, version query, the 16 item
  queries, `aa000005` at 261.7 s; the unit dropped off 1.5 s later (12:34:42.9, the unplug), before its answer,
  before `aa000006` and before any data. So nothing was written; the unit should still hold GK32K.
- **The 16 item waits are the same in update mode** (5.6, 5.5, ..., item 5 35.5 s, 9 25.6 s, 14 13.8 s, 15 129.8 s):
  neither the file nor the mode changes them.
- Still open from this pair: the full update-mode flash (the end and the version byte); not needed for a first
  flasher, since the opening is identical.

## Recording 6: `20261204-135008_gk32k-update2-canceled.pcapng` (update mode, Updater's "last update failed" notice)

Owner: update mode; on opening, the Updater at once showed a notice that the last update had failed (recording 5's
unplug), before Offline Mode was chosen; cancelled.
- The unit's answers are **the same as after clean boots** (the version answer has `00` at 0x12). So the "last update
  failed" notice doesn't come from anything the unit said in these messages; the Updater likely remembers it itself
  (not in its preferences file, `com.line6.line6updater`).
- One difference: the address words read `0410ef03` / `ef030410` instead of `0110ef03` / `ef030110` in every
  message of this session. Open: a per-session or per-connection number? (Check in recording 7.)
  **Explained (2026-12-04)** by Fretwire's protocol notes (`github.com/john-baxter-dev/fretwire`, `docs/protocol.md`,
  "Channels"): the header is `len, src channel, dst channel, seq, type, offset`, and `ef03` is the device's
  primary channel; `0110` / `0410` is the **host's** channel id, which the host picks per session. So the Updater
  speaks the same framed protocol as HX Edit (Fretwire's `MI_00`), on the primary channel `ef03`; the flash is
  ordinary frames there (`aa0000NN` commands, chunked writes with the running offset), not a separate mode.

## Recording 7: `20261204-135302_gk32k-update2.pcapng` (GK32K again, from update mode, complete, 2026-12-04)

Owner: footswitches 6 + 12 at power-on, flash, the unit booted, Updater quit, recording stopped.
- 49 min; 181,196 data pairs from 255 s to 2,846 s; enumerated again at 2,894 s after the restart command.
- **The flash is the same in update mode as in normal mode** (recording 4, same file): every command (`aa0000NN`)
  and every reply from the unit match, in order, once the per-message counter and running offset are masked
  (the 11,646 command and reply lines differ in nothing; the one diff line was a data message whose bytes
  happened to start with `aa00`). The 16 item waits match too, and the version answer has `00` at 0x12.
- What differs is only how the data is cut into messages (a 508- or 52-byte message here and there, and the
  message type `0004` vs `000c` on a few `aa000007` messages): pacing, not content. The flasher has to follow the
  unit's flow control rather than replay fixed message sizes (Fretwire's `docs/safety.md`: one credit per 496-byte
  chunk).
- `aa000007` (part start) is sent **5,671 times**, each with an index and a checksum-like word: the image goes over
  part by part. Next to decode: how the parts map to the L6IA's entries.
- So a flasher needs no special handling for update mode: the same sequence works in both.

## Recording 8: `20261204-150633_stock.pcapng` (stock 3.80.0, normal mode, 2026-12-04)

Owner: full backup, Global settings and Hard Gates to defaults, Headphones Monitor 1..3, preset 1 cleared, HX Edit
quit; recording on, Updater opened, stock `Helix_Floor_v3.80.0_0x7d01f5efb.hxf` (MD5 `805caa03...`) flashed; unit
booted (preset rebuild) before the recording stopped.
- 48.8 min; 176,649 data pairs from 290 s to 2,481 s; enumerated again at 2,545 s.
- Data = the stock L6IA (90,449,552 bytes), byte-swapped as before: 5 sampled messages at consecutive offsets 512
  apart (from 43,021,964).
- **The Updater treats the official file exactly like our builds**: the same command sequence and the same replies
  as GK32K's (recording 4), with only file-dependent differences:
  - the identifier in `aa000005` (`...b0c70500 474010e1 a902da6d` here);
  - **5,529 parts** (`aa000007`) against GK32K's 5,671 (our builds add 142 parts), and the matching number of
    acknowledgements.
- The 16 item waits again match (item 5 34 s, 9 24 s, 14 13 s, 15 124 s).
- So recordings now cover: two different custom builds and stock, normal and update mode, plus normal and
  update-mode boots. Enough to start decoding the part headers (`aa000007`: index, checksum) against the L6IA's
  entries, and the 76-byte table.

## Decoded: the flash sequence (2026-12-04, from recordings 4, 7 and 8)

All messages are Fretwire-style frames on the device's primary channel `ef03` (16-byte header: length, host /
device channel, sequence, type, running offset). Host commands start `aa0000NN`; numbers below are little-endian.
The L6IA image (the .hxf's unpacked `data` chunk) has **16 entries** (`tools/l6ia.py`): stock entry 0 type 2 (main
app), entry 1 type 3 (the same image again: identical size and sums), entries 2..15 type 6 (data). **There is no
type-1 entry in the Floor .hxf, so nothing the Updater sends from it is a boot-loader image.**

1. **Open** (channel open, version query `...0500...` answered with `P21`), then `aa000001`, `aa000003`,
   `aa000002` (short exchanges; meaning not yet decoded).
2. **"Gathering Information"**: `aa000004 <i>` for each entry slot i = 0..15. The unit answers "busy" once a second,
   then 44 bytes: `01000000 00000000 00008003 <type> 00000000 04000000 ...`, i.e. the entry marker `0x03800000` and
   the type (2, 3, then 6), as in the image's entry headers. **The wait scales with the entry's size** (~0.4 MB/s:
   entry 15, 54 MB, ~125 s; entry 5, 12.7 MB, ~34 s; entry 9, 10.7 MB, ~25 s): the unit is working through its
   stored copy of each entry (checking or preparing it); the exact work isn't visible on USB.
3. **Per entry, in order 0..15:**
   - `aa000005 <entry> 0 <words> <h1> <h2>`: the entry header's size (32-bit words) and its two Fletcher-style sums
     (`h1`, `h2`). The unit answers 76 bytes: `01000000 00100000 04000000 01000000 01000000 10270000 02000000
     01000000 10270000 03000000 01000000 88130000 04000000 02000000 01000000`. `0x1000` matches the part size in
     words; `0x2710` (10,000) and `0x1388` (5,000) look like timeouts in ms (a guess).
   - `aa000006`: start.
   - **Parts**: `aa000007 <part> <a> <b> <words>` followed by the data, for each **16 KiB** piece of the entry's
     body (sub-header + payload, as stored in the L6IA), the last piece shorter. `<part>` counts from 0 within the
     entry; `<a> <b>` are the same Fletcher-style sums as the entry header's (`l6ia.fletcher_words`), over that
     piece; the data is the piece **byte-swapped** (32-bit words as little-endian). Each part is carried by several
     frames (cut by the unit's flow control) and acknowledged with a 24-byte reply of zeros.
   - `aa000009`: end of entry. The unit answers "busy" once a second until it is done (seconds for most entries,
     ~26 s after entry 15).
4. **Restart**: `aa00000a 01`; the unit drops off USB ~3.5 s later and comes back ~36 s later with the same ID.

Checked: **every part header and every entry start** in the stock recording (5,529 parts, 16 entries) and in
GK32K's (5,671 parts, 16 entries) equals what the sequence above computes from the respective .hxf, with no
mismatch; sampled data matches too. So the Updater sends nothing that isn't derived from the .hxf, plus the fixed
commands.

Still open, before any flasher: the meaning of `aa000001/2/3` and of the 44- and 76-byte replies' other fields;
what a non-zero part acknowledgement or a failed `aa000009` looks like (none in these recordings: all succeeded);
the frame-level flow control (Fretwire's notes cover it for HX Edit).

## Then

Check each recording (packet count, the Helix's transfers, total payload vs. the .hxf size), decode the protocol
offline, write the notes here. A flasher only after that, sending exactly what the Updater sends, **never the
bootloader**; first test with a known-good build and the Updater ready as the fallback.
