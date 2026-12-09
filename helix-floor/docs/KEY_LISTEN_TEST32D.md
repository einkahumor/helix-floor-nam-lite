# Test builds 32D / 32E: bisect of 32C (the DSP part of GK32)

Status: **32D and 32E both FAILED on the unit 2026-12-02 (owner: "Both fail to boot").** Common to both: piece 3 (0x104's code overwritten) and the phones' read (238) running ListenOut with 2 DM words; the first is the likely cause. Next: GK32F ([KEY_LISTEN_TEST32F.md](KEY_LISTEN_TEST32F.md)), the full GK32 with ListenOut shortened to leave 0x104's code stock. Built 2026-12-02. From [KEY_LISTEN_TEST32A.md](KEY_LISTEN_TEST32A.md): 32A (main-program hook)
and 32B (new DSP1 parameter) boot; **32C (the DSP part) does not**. 32C is split here.

Command as 32A..C with `--route-part=dsp238` (32D) or `--route-part=dspout` (32E) (`stage_listen_route.py --part`).

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK32D | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32D_TEST_GK32D.hxf` | `1b7766871feccdb01d14915de6529182` | `build_gk32d.log` |
| GK32E | `..._GATEKEY32E_TEST_GK32E.hxf` | `9d2ced453b476d146837db5d37032d8f` | `build_gk32e.log` |

32C's DSP part, in three pieces:
1. **Own control / startup functions** for row 0x105 (LC / LI: the first ISA code the stock C side calls for a
   control or an init; up to GK31 row 0x105 used the stock read's VISA ones).
2. **The four output reads** (1/4", XLR, Digital L / R) running ListenOut, 2 DM words each.
3. **The code region filled to the end** (96 of 96): this is the first build that overwrites stock primitive 0x104's
   process code (0x8ea4e..0x8ea66; GK31 ended at 0x8ea38). Nothing found uses 0x104 (no Blob 0 member, no model
   blob, no direct call in the DSP code), but its registry row still points there.

- **32D** = 32C with the four outputs back to the stock reads (only 238, the phones, gets 2 DM words): pieces 1 + 3.
  Offline diff against 32C: Blob 0 members 123 / 145 / 167 / 182 type and DM words only.
- **32E** = 32C with row 0x105's control / startup back to the stock read's (ours unused): pieces 2 + 3. Offline diff
  against 32C: two words of row 0x105 only. (Without our startup function the outputs' state word 1 is not cleared;
  boot test only, **don't turn Listen On** on 32E.)

Ruled out offline for 32C: DSP1 data memory (19,186 of the heap's 19,212 words); the control / startup calling
convention (matches the stock functions' disassembly); a direct call into the overwritten region. Every build check
passes for both.

## On the unit

Each from GK31 (or straight from one to the other):
1. Boots to the grey "GK32D" / "GK32E" tag? A preset plays on phones, 1/4" and XLR?
2. 32D only: Listen On on a Hard Gate: phones = the key, 1/4" / XLR normal (as GK31).

| 32D | 32E | Means | Next |
|---|---|---|---|
| fails | boots | piece 1: our control / startup functions | rewrite them (e.g. as VISA-callable wrappers, or a stock control) |
| boots | fails | piece 2: the outputs running ListenOut | split: one output only, or DM words only |
| fails | fails | piece 3: overwriting 0x104's code | move ListenOut's tail elsewhere (keep 0x104 intact) |
| boots | boots | only pieces 1 + 2 together | pair test |

How they failed (owner, 2026-12-02): the "Boot Failure" screen with a small red **-33** top left. (The scribble strip text "0 GtrLo SPDIFR Mute 0 / 0 On On On 38:0" shows when entering update mode (footswitches 6 + 12), not on the failed boot: unrelated.) -33 is the same error as GK13's DSP1 member-count overflow (KEY_LISTEN_TEST13.md), i.e. a DSP-side start failure, which fits the DSP part being the cause.

Risk: one of the two will likely not boot, by design. Recovery: **GK31** (footswitches 6 + 12 at power-on if it
won't boot, then the Line 6 Updater). Before installing other firmware: Headphones Monitor back to 1..3.
