# Test build 18: hook probes (diagnostic)

Status: **ran on the unit 2026-11-25: VOID (control failed).** Owner: after saving a new Favorite the line still
showed only dots, so the line never shows the probes and they tell nothing. No freeze. Cause (found afterwards):
the Global Settings version line is formatted once, at boot (`0x280c4258`, called from the UI task's startup
sequence `0x2811525c` -> `0x2811431c` -> `0x280933bc`): `snprintf` copies the format string into the widget's
own buffer, so later writes to the format string never reach the screen. Next: a probe the owner can see after
the fact (a block value), not this line.

Built 2026-11-24. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --hook-probe --tag "GK18....."` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY18_TEST_GK18-----.hxf`, MD5 `7051e5375abb42f3845f75d128cd02b0`
(log `build/build_gk18.log`). Code: `floor/save_guard_arm.py` (`_probe`, `probe=True`), `floor/load_guard_arm.py`;
test `floor/test_probe.py`.

A diagnostic build, not a feature: not meant to stay installed.

Why: GK17 ([KEY_LISTEN_TEST17.md](KEY_LISTEN_TEST17.md)) showed hook B runs (user default / Favorites), but
hooks A (preset save) and C (preset load) never act on a Hard Gate in a preset, though the static call graph says
both are on those paths and factory presets store the gate as the hooks expect (item type 6, preset id 122).
Possible reasons: the hook never runs; it runs but never on the gate; it sees the gate with fewer than 9 values.
The probes tell which.

## What changed from build 16 (GK16)

GK17's marker is not in this build (Key stays as you set it). GK16's three hooks are unchanged in what they do to
blocks; each also writes a letter into the tag text of the Global Settings line, which reads
**`GK18..... Firmware 3.80.0...`** at boot. The five dots, left to right:

| Position | Hook | `.` | small letter | capital letter | after the capital |
|---|---|---|---|---|---|
| 1, 2 | A, preset save (packer) | never ran | `a`: ran on some block, never on a Hard Gate Mono | `A`: ran on a Hard Gate Mono | its value count: `9` expected (`5` = only the stock knobs) |
| 3, 4 | C, preset load (unpacker) | never ran | `c` | `C` | its value count |
| 5 | B, block copy (default / Favorite / compare) | never ran | `b`: ran, never on a Hard Gate | `B`: ran on a Hard Gate | |

Letters only move forward (`.` -> small -> capital) until the next boot. The count is the last Hard Gate's.
(A count of 10 or more shows as `:` `;` `<` ...)

Only Entry 0 changes: the three cave pieces grow (A + B 124 -> 236 bytes at `0x1001f2a8`, C 64 -> 120 at
`0x1001f394`), the same three sites as GK16, and the tag text. The hooks write only those five characters
(`0x280c4230..34`; checked: no other memory). The tag stage allows exactly these three literals pointing into the
Global Settings string, and only with this tag. (The Global Settings string has room for 9 tag characters, not 10:
`MAX_TAG` fixed.)

Offline vs GK16, by address: seg0 differs only in the cave (`0x1001f2ae`, 182 bytes; seg0 +168 B); the main program
in the two tag strings (`0x280c422f..`, `0x28114f63..`), site C's address bytes (`0x28101222`, the cave moved)
and site B's (`0x28138502`); site A unchanged. Entry 1 and all other entries stock / as GK16. The hook code and
all three sites read back from the built file as built. Every build check passes (KernelCheck, phones-menu, bus-peek,
key-listen simulator, ALL OK, guard / IR-title tests, save guard 30, load guard 54, probes 32; model_blob 861 of 862
as known).

Checks: `test_probe.py` (32 cases): A, B and C with probes do exactly what GK16's do to the body and the calling
state, the letters change as in the table, nothing else in memory is written; a wrong address, preset id or
position fails it. Plus GK15 / GK16 tests (the builds without probes are byte for byte as before) and every build check.

## On the unit

Headphones on; guitar in **Guitar In**. Read the Global Settings line (the one with the firmware version) after
each step and write the five characters down.

1. Boots, grey "GK18.....". Open Global Settings: the five characters right after boot (the boot loads a preset,
   so C may already show).
2. Load a preset with a Hard Gate (or add one and save first). Characters?
3. On a scratch preset with a Hard Gate (Listen On): **Save**. Characters?
4. Load another preset and come back. Characters? Listen On or Off?
5. Control: save the Hard Gate as a Favorite. Position 5 should be `B` (shows the display updates).

| Result | Means |
|---|---|
| position 5 stays `.` after step 5 | the line doesn't refresh (or the write doesn't land): the probe tells nothing; GK17 back |
| A `.` after a save | the preset save doesn't use the packer at 0x280fff68 at all |
| A `a` | the save packs blocks, never the gate: the gate goes another way |
| A `A5` / `C5` | the gate is packed / unpacked with only its 5 stock values; the added knobs live elsewhere |
| A `A9`, Listen still On | hook A runs and zeroes, yet the preset comes back On: the load restores it from elsewhere |
| C `.` after a load | preset load doesn't use the unpacker at 0x28100064 |
| Freeze when the first letter would appear (often at boot) | the tag text can't be written | GK17 |

Risk: **medium**: the hooks write into the firmware's own text in memory. If that memory is write-protected, the
unit freezes the first time a hook runs, likely at boot (it loads a preset). Recovery: **GK17** (or GK16),
footswitches 6 + 12 at power-on. Before installing other firmware: Headphones Monitor back to 1..3.

## Follow-up (no build): HX Edit export, 2026-11-25

Owner exported two presets (same Hard Gate, Listen On / Off, Low / High Cut set to marker values, saved and
rebooted first) as `build/ListenOn.hlx` / `build/ListenOff.hlx`. **Inconclusive:** HX Edit writes only the gate's
5 stock knobs; Key, Low Cut, High Cut and Listen are dropped, so the files can't show what the unit stores. The
only block difference: `"@favorite": 1` on the Listen On gate. Next: GK19, a marker hook A writes into the saved
gate (Key = DI).
