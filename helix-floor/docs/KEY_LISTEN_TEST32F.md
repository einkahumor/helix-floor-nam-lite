# Test build 32F: Key Listen Output routing, with stock primitive 0x104 kept

Status: **FAILED on the unit 2026-12-03: does not boot, "-33" again (owner).** So 0x104's code was not (or not the only) cause. What 32C..32F all share: the phones' read 238 changed, in memory (2 DM words, Blob 0 + row 0x105) and in code (ListenOut instead of ListenRead). Next: [KEY_LISTEN_TEST32G.md](KEY_LISTEN_TEST32G.md) (32G memory only, 32H code only). Built 2026-12-02.

Why: GK32 did not boot. Bisect ([KEY_LISTEN_TEST32A.md](KEY_LISTEN_TEST32A.md), [KEY_LISTEN_TEST32D.md](KEY_LISTEN_TEST32D.md)):
32A / 32B boot, 32C (the DSP part) does not, and **32D and 32E both fail**. What they share is that GK32's ListenOut
filled key_listen's code range to its end (96 of 96 instructions) and so **overwrote stock primitive 0x104's process
code** (`0x8ea4e..0x8ea66`; every build up to GK31 ended at `0x8ea38`). Nothing found refers to 0x104 (no Blob 0 member,
no model blob, no DSP code or data word but its own registry row), yet that is the one thing new in both. (The other
thing both share: the phones' read 238 running ListenOut with 2 DM words.)

GK32F = **GK32 in full** (`--route-part` not given), with ListenOut rewritten shorter so 0x104's code stays stock:

Command (from `floor/`): `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters --key-listen
--key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table --assign-guard
--clear-listen --listen-all-panels --listen-warn --listen-out --listen-route --tag GK32F`

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK32F | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32_TEST_GK32F.hxf` | `91eaff8f9e5c97f2d7b0ef22ad404999` | `build_gk32f.log` |

## What changed from GK32

Only Entry 2's code in key_listen's range (`floor/stage_listen_route.py`):
- ListenOut + its control / startup: 80 -> 54 instructions; the whole range now holds **70 words, `0x8ea06..0x8ea4c`**.
  `0x8ea4e..0x8ea66` (0x104) is stock; the stage asserts both (code end <= `0x8ea4e`, every other PM word unchanged).
- Same behaviour, done in fewer instructions: one replacement loop shared by the phones and the outputs (the phones
  then copy DSP0's feed into bus 11 in a separate 32-word loop, after the loop has read it); both channels addressed
  from one pointer; the C runtime's constant modifiers (M6 / M14 = 1, which stock code uses too) instead of setting
  our own.
- Dropped: ListenOut's own check that the selected value is 2..4. Only the four output reads (1/4", XLR, Digital L/R)
  and the phones run ListenOut (the build asserts it), and on those the comparison "Listen Output == this output's
  value" already gives exactly that. The simulator now tests those buses only.
- Everything else as GK32: Blob 0, blob 2's map, the HD2_AppDSP1 parameter, hook R.

Checks: every build check passes (KernelCheck, relocation, `ALL OK`, every guard test, hook R 23 cases); the SHARC
simulator on the built Entry 2, 358 cases (the four output buses x every Listen Output value x flag patterns, the
phones' hand-over, two blocks with ListenWrite, control, init); 862 of 862 model blobs round-trip. Offline diff
against GK32: Entry 2 PM `0x8ea1b..0x8ea65` (the new code, and 0x104's words back to stock) and row 0x105's init /
control words only; Entry 0 only the tag text and its CRC; every other entry identical. Against stock: `0x8ea4e..0x8ea66`
identical, 0x104's row untouched.

## On the unit

The GK32 test ([KEY_LISTEN_TEST32.md](KEY_LISTEN_TEST32.md), "On the unit") with this build:
1. Boots, grey "GK32F". Play a preset: phones, 1/4" and XLR sound as before (no Listen On anywhere).
2. Key Listen Output = **Phones**. Listen On on a Hard Gate: phones = the key; **1/4" and XLR normal**. Listen Off.
3. **1/4"**, wait a second, Listen On: phones and 1/4" = the key, XLR normal. Listen Off: 1/4" normal at once.
4. **XLR**: the same, XLR = the key, 1/4" normal.
5. (If possible) **Digital**.
6. Listen On with the setting on XLR, then setting -> Phones: XLR normal within about half a second. Clear Listen.
7. Setting on XLR, power-cycle: XLR normal; Listen On: XLR = the key. Listen Off.
8. Setting on 1/4", Listen On, change Headphones Monitor: 1/4" still the key. Listen Off; Headphones Monitor back.
9. A gate on the other path: steps 3 / 4 the same.
10. Regression: exclusive Listen, Clear Listen, the warning, Headphones Monitor, Volume knob, Global EQ.

| Result | Means | Next |
|---|---|---|
| Boots, 1..10 as described | the 0x104 overwrite was the cause; routing works | done; then the code-space build |
| Doesn't boot | not (only) 0x104: the phones' read running ListenOut / its 2 DM words | GK31; a build with 238 back on ListenRead |
| Boots, steps 2..9 wrong | the routing itself | GK31 at once if the key reaches a wrong output; report which steps |
| Freeze (UI) | hook R (32A booted, but only with a placeholder that sends nothing) | GK31 |

Risk: **medium-high**, as GK32: first change to DSP1's main-output reads, and the cause of GK32's failure is inferred,
not proven. Recovery: **GK31** (footswitches 6 + 12 at power-on if it won't boot, then the Line 6 Updater). Before
installing other firmware: Headphones Monitor back to 1..3.
