# Test build 31: the "Key Listen Output" Global Setting (setting only)

Status: **PASSED on the unit 2026-12-02** (owner: "All pass", steps 1..7). Built 2026-12-01. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --clear-listen --listen-all-panels --listen-warn --listen-out --tag GK31` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY31_TEST_GK31.hxf`, MD5 `877e5c92f6c37f93b24a07fd5696f5db`
(log `build/build_gk31.log`). Code: `floor/listen_out_arm.py`, test `floor/test_listen_out.py`. Research:
[KEY_LISTEN_OUTPUT.md](KEY_LISTEN_OUTPUT.md). Builds on GK30 ([KEY_LISTEN_TEST30.md](KEY_LISTEN_TEST30.md), passed).

Why: owner, 2026-12-01: a global Listen Output. Values **Phones (default), 1/4", XLR, Digital** (Multi dropped: it
makes no sense for Listen). The value is **kept over a power-cycle**. Placed after Headphones Monitor (owner's layout).

This build is **the setting alone**: nothing reads it yet, so Listen still plays in the phones only, whatever it is set
to. GK32 makes it route.

## What changed from build 30 (GK30)

Only the main program (Entry 0, ARM):

- The setting is stored as main-store ID 74, which stock leaves unused (empty label, no stock read or write, stock
  limits 0..1 with default 1, so a unit already holds 1 = Phones there). It is saved like any Global Setting.
- Label "Key Listen / Output" in ID 74's empty slot of the label table.
- Global Settings > Ins/Outs, pages 3 and 4 (six knobs a page):

  | | Knob 1 | 2 | 3 | 4 | 5 | 6 |
  |---|---|---|---|---|---|---|
  | Page 3 | Re-amp Src (USB 7) | Re-amp Src (USB 8) | Volume Knob Controls | Headphones Monitor | **Key Listen Output** | Digital Output |
  | Page 4 | Digital Out Level | Sample Rate | | | | |

  (Stock: page 3 knob 5 Digital Output, knob 6 Digital Out Level; page 4 knob 1 Sample Rate.) Every reader of this
  table looks items up by page and knob; none expects a setting at a fixed place.
- Hook L on the settings' limits fill (`0x2814ea2c`, 10 bytes): ID 74 = a whole number 1..4, default 1. Every other
  setting goes on to the stock code.
- Hook F on the value-text function (`0x280941c0`, 10 bytes): ID 74 shows Phones / 1/4" / XLR / Digital. Everything
  else goes on to the stock code.
- The tag digits.

## Checks (offline)

- Every build check passes, plus `test_listen_out.py` (43 cases, Thumb interpreter): ID 74's limits (int 1..4,
  default 1); every other ID reaches the stock limits code with its registers untouched; each name for each value
  and text length (copy of at most 16 bytes, like stock's lists); any other ID, value or type reaches the stock
  text code untouched; the entry patches, label and page table. Nine deliberate breakages (limits, names order,
  ID, return addresses, copy length, table slot) each make it fail.
- Offline diff against GK30: only Entry 0. In it: 204 bytes appended to seg0's cave (`0x1001f904`, 1,584 bytes of
  cave left), the 10 bytes at `0x2814ea2c` (limits) and `0x280941c0` (value text), the label (17 bytes at
  `0x28098426`), Ins/Outs table entries 16..19 (`0x280c3e4c..0x280c3e53`) and the tag digits (`0x280c422f`,
  `0x28114f63`). Nothing else. Model blobs as before (861 of 862; blob 2 and 863 as known).

## On the unit

1. Boots, grey "GK31". Play a preset: sound as before.
2. Global Settings > Ins/Outs, page 3: knob 5 **Key Listen Output**, showing **Phones**. Knob 6 Digital Output.
   Page 4: knob 1 Digital Out Level, knob 2 Sample Rate (both work as before).
3. Turn Key Listen Output: Phones, 1/4", XLR, Digital, and it stops at both ends. Press the knob: back to Phones.
4. Set it to XLR. Power-cycle. It still says XLR. Then set it back to Phones.
5. Listen still plays in the **phones only** whatever the setting says (nothing reads it yet): Listen On on a gate
   with the setting on 1/4" or XLR, the mains carry the normal signal.
6. The other Ins/Outs settings on pages 1..4 show and turn as before (Headphones Monitor's own 7 values, Digital
   Output, Digital Out Level, Sample Rate).
7. Regression: the Key Listen warning, Clear Listen, exclusive Listen.

| Result | Means | Next |
|---|---|---|
| 1..7 as described | the setting works | GK32: the routing |
| 2 shows a number instead of a name | the page draws this value some other way | GK30; report what it shows |
| 3 goes past 4 or below 1, or to 0 / 1 only | the limits come from somewhere else | GK30; report the range |
| 4 back to Phones after the power-cycle | ID 74 isn't saved on the Floor | GK30; report |
| A moved setting doesn't turn or shows wrong | the page table is read by position somewhere | GK30; report which |
| Freeze or reboot (at boot or in Global Settings) | hook L or F | GK30 (footswitches 6 + 12 at power-on if it won't boot) |

Risk: **low to medium.** Two stock functions get an entry hook (the limits fill runs at boot for every setting; the
value text runs on every settings page draw), but each passes everything except ID 74 straight on to the stock code.
Recovery: **GK30** (footswitches 6 + 12 at power-on if needed). Before installing other firmware: Headphones Monitor
back to 1..3. (ID 74's value can stay: stock firmware ignores it.)

## Result (2026-12-02)

PASSED, all steps. Two things the owner saw once and could **not reproduce** (likely set-up slips):

- Listen Output left on XLR came back as 1/4" after a power-cycle. Possible cause if it was real: the setting is
  written by the settings save worker some time after the change, so a power-cycle right after turning
  Phones -> 1/4" -> XLR may keep the in-between value (stock settings would do the same). Not seen again.
- Exclusive Listen (gate 1 On, then gate 2 On: gate 1 went Off), then Clear Listen: gate 2 Off but gate 1 On again.
  No code of ours writes Listen On: Clear Listen (hook J) and exclusive Listen (hook H) only ever write Off, and
  every guard zeroes it. Not seen again. If it comes back: note the exact steps (which block was selected, any
  snapshot change, knob touched).
