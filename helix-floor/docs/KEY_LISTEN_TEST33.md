# Test build 33: Key Listen Output names say "Phones + ..."

Status: **PASSED on the unit 2026-12-06** (owner: "GK33 All Pass", steps 1-4: names shown and fit, routing as GK32L, other settings as before). Installed 2026-12-06 19:10 from the Pi (flasher, 17.7 min). GK33 = the new reference / recovery build.

Why: GK32L PASSED 2026-12-06 ([KEY_LISTEN_TEST32L.md](KEY_LISTEN_TEST32L.md)). The key always plays in the phones too,
also with 1/4" / XLR / Digital selected. The owner dropped the DSP change that would have taken it out of the phones
(2026-12-06: "Dont bother with this fix") and chose names that say so instead: **Phones, Phones + 1/4", Phones + XLR,
Phones + Digital**.

Command (from `floor/`): as GK32L with `--listen-plus --tag GK33`.

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK33 | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY33_TEST_GK33.hxf` | `21630fd6df594a8e9a32fd43864720b4` | `build_gk33.log` |

## What changed from GK32L

Only Entry 0, only hook F's name table (`floor/listen_out_arm.py`, env `LISTEN_PLUS`): the four names, each slot
16 -> 32 bytes ("Phones + Digital" is 16 characters, so it needs a 17th byte for its end), and the index multiply one
step longer. Hook L, the label "Key Listen Output", the page layout, the stored values (1..4) and the routing are
unchanged. Hook F's code 204 -> 272 B, so the hooks after it in the cave move up 68 B (W, B: same code, new address).
The formatter's callers for ID 74 pass a 32-byte (settings page) or 17-byte buffer: both hold the longest name and its 0.

Checks: every build check passes (KernelCheck, relocation, `ALL OK`, every guard test, the SHARC simulators as
GK32L); `floor/test_listen_out.py` 51 cases for both name sets (GK31's and these; buffer lengths 1, 8, 16, 0x11, 0x14, 0x20, 0x40; the
names end in a 0 for 0x11 and up; other IDs / values to stock); hooks W and B 100 cases; 862 of 862 model blobs.
Offline diff against GK32L, by address: Entries 1..15 identical; Entry 0 only in seg0's cave from hook F's names on
(`0x1001f936..`, the new names, then hooks W / B 68 B later), the two site literals that point at W / B
(`0x2814f44a`, `0x28151324`) and the tag; the formatter / limits sites and everything else the same.

## On the unit

From GK32L (same model database: no preset rebuild expected).
1. Install. Boots to the grey **"GK33"** tag. Phones, 1/4", XLR play.
2. Global Settings > Ins/Outs, page 3, knob 5 (Key Listen Output): turn through all four. The value reads
   **Phones**, **Phones + 1/4"**, **Phones + XLR**, **Phones + Digital**. Does the longest fit, or is it cut off /
   squeezed / overlapping the next knob? (Report how it looks.)
3. Routing as GK32L: Phones + XLR, Listen On: XLR and phones = the key; Listen Off; power-cycle keeps it.
4. Other Global Settings show their values as before.

| Result | Means | Next |
|---|---|---|
| 1..4 as described | names done | done; next the code-space build |
| Names cut off / overlapping | the field is narrower than 16 characters | shorter names (e.g. "Ph + XLR", "Phones+XLR"); tell me which |
| Number instead of a name | hook F didn't match (it shows the number for anything it doesn't know) | GK32L; report |
| Doesn't boot / another setting wrong | unexpected (only text and cave addresses changed) | **GK32L** via footswitches 6 + 12; report |

Risk: **low**: text only, in a hook that has run since GK31; the routing hooks are the same code at new addresses.
Recovery: **GK32L** (footswitches 6 + 12 at power-on if it won't boot, then the Updater or the flasher). Before
installing other firmware: Headphones Monitor back to 1..3, Key Listen Output to Phones.
