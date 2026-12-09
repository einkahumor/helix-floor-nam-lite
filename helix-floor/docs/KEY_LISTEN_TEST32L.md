# Test build 32L: Key Listen Output survives a power-cycle (hook B)

Status: **built 2026-12-05; installed 2026-12-06 from the Pi (flasher, 17.7 min, unit back and answering); not tested on the unit yet**

Why: GK32K PARTLY PASSED 2026-12-05 ([KEY_LISTEN_TEST32K.md](KEY_LISTEN_TEST32K.md)): routing works, but after a
restart the audio is back on Phones while the menu still shows 1/4" / XLR (owner's workaround: Phones, then the old
value again). Reading stock 3.80 offline: the boot settings init `0x28151320` (called once, from the boot sequence at
`0x28093292`) loads ID 74 without going through the store write that hook W sits on; only the I/O IDs (0x96..) are
written to the models there. So nothing sends ID 74 at boot and the DSP word keeps the map's init 1 (Phones).

Command (from `floor/`): as GK32K with `--route-part=bootw --tag GK32L`.

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK32L | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32L_TEST_GK32L.hxf` | `c53a70cfc56a6808b38406f51c8edc7d` | `build_gk32l.log` |

## What changed from GK32K

Only Entry 0 (`floor/listen_store_arm.py`, `boot=True`; env `LISTEN_BOOT`):
- **Hook B** on the boot settings init `0x28151320`: its first 8 bytes (`push.w {r4-r8,sb,lr}; sub sp,#0xc;
  movs r4,#0`) -> `ldr.w pc, [pc, #0]; .word cave`. The stock init runs first, unchanged, through a trampoline
  (those 8 bytes, then on at `0x28151328`). If it succeeded, hook B sends ID 74 to HD2_AppDSP1 `keyListenOutput`
  once, the same steps as hook W but **without the "only when it differs" check** (the parameter may already hold the
  value while the DSP word doesn't). No model or no parameter: nothing (stays Phones, the safe direction).
- Hook W itself behaves exactly as in GK32K (same steps; only its literal offsets moved because hook B shares the
  literal pool). Cave 236 -> 400 B (`0x1001f9d0..0x1001fb60`, 1,184 B left), the tag.

Runs once per boot, on the boot thread, right after stock's own model writes for the I/O settings; never on the tick.

Checks: every build check passes (KernelCheck, relocation, `ALL OK`, every guard test, 862 of 862 model blobs);
`floor/test_listen_store_arm.py` 100 cases (hook W's 35 cases on both the GK32K and the GK32L code, hook B 28 cases:
the init's 8 stock bytes run in the interpreter, sent for 1..4 also when the parameter already holds the value, a
failed init / get / no model / no parameter / enum error send nothing, the lock always released, r0 and r4..r11
returned; site encodings). Offline diff against GK32K: Entry 0 only: the 8 bytes at `0x28151320`, hook W's literal
loads, hook B appended in seg0's cave, the tag; every other entry identical.

## On the unit

From GK32K (same model database: probably no preset rebuild).
1. Install. Boots to the grey **"GK32L"** tag. Phones, 1/4", XLR play.
2. Key Listen Output = **XLR**, power-cycle. XLR normal. Listen On (Hard Gate, Self or Guitar): **XLR and phones = the
   key** without touching the setting. Listen Off: XLR normal at once.
3. **1/4"**, power-cycle, Listen On: 1/4" (and phones) = the key, XLR normal. Listen Off.
4. **Phones**, power-cycle, Listen On: only the phones = the key. Listen Off.
5. Quick re-check of GK32K's steps: change the setting with Listen On (XLR -> Phones: XLR normal at once), Headphones
   Monitor change keeps the routing.
6. Regression: other Global Settings change as before; boot time as before.

| Result | Means | Next |
|---|---|---|
| 1..6 as described | routing survives a restart | done; then the phones-exclusive build |
| Still Phones after a restart | the model isn't there yet at the init's end, or the DSP takes the map's init after it | report; a later boot moment |
| Doesn't boot / freezes at boot | hook B (the init trampoline or its model calls) | **GK32K** (or GK31) via footswitches 6 + 12; report |
| Key on an output with the setting on Phones | the value mapping | **GK32K at once**; report |
| Another Global Setting misbehaves | unexpected (hook W unchanged) | **GK32K**; report which |

Risk: **medium-low**: hook B runs once at boot, after the stock init, with the same calls hook W already makes on the
unit; but it sits in the boot sequence, so a fault there means no boot. Recovery: **GK32K** (footswitches 6 + 12 at
power-on if it won't boot, then the Updater or the flasher; GK31 if needed). Before installing other firmware:
Headphones Monitor back to 1..3, Key Listen Output to Phones.
