# Test build 32J: GK32I without hook R (the preset-rebuild freeze)

Status: **PASSED on the unit 2026-12-04 (owner: "32J all pass")**: the preset rebuild finished, Haelsaeri Gate plays, Listen reaches the phones (ListenOut's phones path works: the M-register fix), outputs normal, no regressions. So **hook R froze GK32I's rebuild**; the DSP part and the model database are fine. Built 2026-12-03.

Why: GK32I booted but froze at "Rebuilding preset 263 of 1024" ([KEY_LISTEN_TEST32I.md](KEY_LISTEN_TEST32I.md)).
Key Listen Output was on Phones (owner, 2026-12-03), but that does not keep hook R quiet: every ~0.5 s, whatever the
setting, it takes the settings lock 0x284e8098 on the UI tick and walks HD2_AppDSP1's parameters through the model
API (0x28116710 / 0x2811672c / 0x28116734) and reads the value (0x281167d0); it only skips the send. GK32A (hook R
alone) booted, but its model database was GK31's, so it **never ran during a preset rebuild**. GK32B (the model
database alone) and GK32I change the database, so they rebuild every preset on the first boot. A UI-tick hook holding
the settings lock and calling the model API while the rebuild runs is the most likely cause of a freeze at a
seemingly random preset. Preset 263 (USER 1 02D "Haelsaeri Gate", the first with a Hard Gate on DSP1) may be a
coincidence; this build tells the two apart.

Command (from `floor/`): as GK32I with `--route-part=nohookr --tag GK32J`.

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK32J | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32J_TEST_GK32J.hxf` | `fa929231ba8c01c9923a58d1f65aec18` | `build_gk32j.log` |

## What changed from GK32I

Only Entry 0: no hook R (the class-3 tick runs hook K as in GK31). Entry 2, Blob 0, blob 2 and Entry 4 are GK32I's.
Nothing sends the setting, so the Listen Output word keeps the init's 1 (Phones): **Listen reaches the phones only**,
whatever Key Listen Output says. So the 1/4" / XLR / Digital routing is not testable on this build.

Checks: every build check passes (KernelCheck, relocation, `ALL OK`, every guard test); the listen-route simulator
357 cases (M registers dirty). Offline diff: against GK32I, Entry 0 only (hook R gone); against GK31, Entry 0 only the
tag text and its checksum bytes, Entries 2 / 4 / 5 as GK32I (Blob 0, blob 2, composite 0x600001).

## On the unit

From GK31:
1. Install. **Does the preset rebuild finish** (past 263 of 1024) and the unit boot to the grey "GK32J" tag? A
   preset plays on phones, 1/4" and XLR.
2. Load USER 1 02D "Haelsaeri Gate": plays normally.
3. Key Listen Output on anything. Listen On on a Hard Gate on DSP0, then on DSP1 (Self and Guitar): **phones = the
   key** (this is ListenOut's phones path; it was silent on 32H); 1/4" and XLR normal. Listen Off.
4. Regression: exclusive Listen, Clear Listen, the warning, Headphones Monitor, Volume knob, Global EQ.

| Result | Means | Next |
|---|---|---|
| Rebuild finishes, step 3 works | hook R froze GK32I's rebuild; ListenOut works on the phones | redo hook R so it stays out of the rebuild (no model calls until the rebuild is over, or no lock on the UI tick) |
| Rebuild finishes, step 3 silent | hook R froze the rebuild; ListenOut's phones path still wrong on the unit | GK31; compare ListenOut with ListenRead |
| Freezes in the rebuild again | the DSP / model-database part with this preset (not hook R) | GK31; a 32B-only build rebuilding with Haelsaeri Gate present |
| Doesn't boot | the four outputs' type change | GK31; bisect |
| Key on 1/4" or XLR | the word's init isn't Phones | **GK31 at once**; report |

Risk: **medium**: hook R is gone; the DSP part is GK32I's, which booted. The rebuild may freeze again (then the unit
needs GK31 through footswitches 6 + 12). Recovery: **GK31** (footswitches 6 + 12 at power-on if it hangs or won't
boot, then the Line 6 Updater). Before installing other firmware: Headphones Monitor back to 1..3.

## Next: GK32K, hook R replaced (plan, 2026-12-04)

Hook R called the model API (0x28116710 / 0x2811672c / 0x28116734 / 0x281167d0) from the UI tick every ~0.5 s,
including while the first-boot preset rebuild was running; stock never touches the models from the tick. Stock makes
the same calls only from the settings store write `0x2814f448` (I/O IDs: model 0x2814f898, send 0x2814f8a6) and the
I/O sync `0x28150f48`, both on the paths stock itself picks. Plan:
- no tick hook; a wrapper on the store write `0x2814f448` (hook S's trampoline pattern): stock first, then for ID 74
  only, under the settings lock, find `keyListenOutput` and send the value (hook R's step 2..3, without the PGET).
- So the value is sent when the owner changes Key Listen Output, and at boot if the settings load passes ID 74 through
  the store write (the generic load at `0x28150e8c` calls it per ID) after DSP1's model exists. If the model isn't
  there yet at that point, nothing is sent and routing stays Phones until the setting is changed (the safe direction);
  power-cycle step 7 shows which.
- Never called during the rebuild unless stock's own store write is.
