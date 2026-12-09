# Build tag on the unit (planned for build 5)

Status: **build 5 PASSED on the unit 2026-11-22.** Boot screen: grey "GK5", white "Firmware 3.80.0"
(no hash there, unlike stock's white "Version 3.80.0-7d01f5e": the boot screen's white part evidently
comes from somewhere else than predicted; cosmetic, not investigated). Global Settings: "GK5 Firmware
3.80.0-7d01f5e" as expected. Everything else as build 3.

Built 2026-11-22. `build_floor2.py <stock> --phones-menu --gate-key --tag GK5`
-> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY3_TEST_GK5.hxf` (MD5
`be03b3aca563f0d7be68c2315ea7e751`) = build 3 + the tag. Code: `floor/stage_build_tag.py` (stock bytes,
one reference each, no pointer into either string, nothing else changed; checked in the build).
Against build 3: Entries 1..15 identical; Entry 0 differs only in the two strings and its header
checksum (bytes 8..11). KernelCheck, l6ia_verify ALL OK, guard and IR-title tests pass.
Expected on the unit: boot screen grey "GK5", white "Version 3.80.0-7d01f5e"; Global Settings
"GK5 Firmware 3.80.0-7d01f5e".

Earlier: every build showed stock "3.80.0", so the unit couldn't tell which test build is installed.

## Where the text is (Entry 0, stock 3.80.0)

| Text | Address | References | Shown |
|---|---|---|---|
| `Firmware Version %01d.%02d.%01d%c` (34 chars + NUL, 2 pad bytes, then `7d01f5e`) | `0x280c422c`, right after `Global Settings` | one literal, at `0x280c443c` | Global Settings, exactly where: user to check |
| `Firmware` (8 chars + NUL, 3 pad bytes) | `0x28114f60`, after `Icon_Firmware` | one literal, at `0x281155ec` | the boot screen (the user sees it there) |

## On the unit (user, 2026-11-22)

Global Settings and the boot screen both show **"Firmware Version 3.80.0-7d01f5e"**; on the boot screen
"Firmware" is grey and the rest white. So the `%c` is `-` and the build hash `7d01f5e` is appended.

More strings found:

| Text | Address | References | Use |
|---|---|---|---|
| `7d01f5e` (exactly 8 bytes with its NUL, code right after) | `0x280c4250` | 4: `0x280c4440` (Global Settings, beside the format's), `0x280fdb90`, `0x2810d604`, `0x2810e018` | appended on both screens, and 2-3 other places (maybe what USB / HX Edit reports): **leave it alone** |
| `Version  .  . ` (digits poked in) | `0x28115244` | 1: `0x281155c0`, beside the boot screen's `Firmware` ref `0x281155ec` | the boot screen's white part |

**Choice:** the boot screen's grey label `Firmware` (1 reference, room for 11 characters) becomes the tag,
e.g. "GK5" -> grey "GK5", white "Version 3.80.0-7d01f5e". Global Settings' format (1 reference, room for
36 characters) becomes `<tag> Firmware %01d.%02d.%01d%c` -> "GK5 Firmware 3.80.0-7d01f5e". The version
numbers and the hash stay untouched.

## Plan

- A build option that every build gets from now on, with the tag set per test build (e.g. `PM`, `GK4`,
  `GK5`, later `GK4L` for Listen).
- Text only, no code: rewrite the strings in place within their bytes, the same printf conversions
  in the same order. The tag goes **before** the version: the trailing `%c` may be a NUL, which would
  cut anything after it. E.g. `GK5 Firmware %01d.%02d.%01d%c` -> "GK5 Firmware 3.80.0".
- Before building: check nothing else reads these strings (the Updater and HX Edit get the version
  elsewhere), and how the boot screen builds its line (`Firmware` alone, or with the version
  appended, and how much room the widget has).
- Open: which Global Settings view draws the format string (user to look after installing build 4).
