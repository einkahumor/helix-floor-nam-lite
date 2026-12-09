# Test build 32K: Key Listen Output routing, sent from the settings write (hook W)

Status: **PARTLY PASSED on the unit 2026-12-05** (installed over stock with the fork session's flasher, so the first
boot rebuilt every preset: no freeze). Owner: "All pass except one, maybe two things":
- **Step 7 fails (no boot send):** after a restart the menu keeps 1/4" or XLR, but the audio is back to Phones; setting
  Phones and then the old value again fixes it. So the value doesn't reach the DSP at boot (either the boot load
  doesn't pass ID 74 through the store write after DSP1 is up, or hook W skips it because the model already holds the
  value while the DSP word is back at the map's init 1).
- **Spec change:** with 1/4" or XLR selected, the key should not also be in the phones (or the value names must say
  "+ Phones").
Everything else as described: routing to 1/4" / XLR, Listen Off, switching back to Phones, Headphones Monitor change
(step 8), the other path, regressions, other Global Settings.

Why: GK32I froze in the first-boot preset rebuild; GK32J (the same without hook R) passed 2026-12-04, so hook R's
model calls from the UI tick every ~0.5 s were the cause ([KEY_LISTEN_TEST32J.md](KEY_LISTEN_TEST32J.md)). Stock
calls the models only from the settings store write and the I/O sync, never from the tick.

Command (from `floor/`): as GK32I with `--route-part=storew --tag GK32K`.

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK32K | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32K_TEST_GK32K.hxf` | `a5d8aa6b15f4c62ea87e7cad9e513abb` | `build_gk32k.log` |

## What changed from GK32J

Only Entry 0: **hook W** (`floor/listen_store_arm.py`, 236 B in the seg0 cave) on the settings store write
`0x2814f448` (its first 10 bytes -> a jump to the cave; the stock bytes run in a trampoline). The stock write runs
first, unchanged, for every setting. Then, **only when ID 74 (Key Listen Output) was written**, hook W does what
hook R did once: reads ID 74, takes the settings lock, finds `keyListenOutput` on HD2_AppDSP1 and sends the value if
it differs. Nothing runs on the tick (the tick is hook K's, as in GK31 / GK32J).

So the value reaches the DSP:
- when you change Key Listen Output (always);
- at boot, only if the stock settings load writes ID 74 through the same store write after DSP1's model exists.
  Not proven; if not, after a power-cycle the routing is Phones until the setting is changed (the safe direction;
  step 7 shows it).

Checks: every build check passes (KernelCheck, relocation, `ALL OK`, every guard test); hook W's test
(`floor/test_listen_store_arm.py`, 36 cases: the trampoline's stock bytes run in the interpreter, other IDs and
failed writes untouched, the write's return value kept, the lock released on every path); the listen-route simulator
357 cases. Offline diff against GK32J: Entry 0 only: the 10 bytes at `0x2814f448`, hook W appended to seg0's cave
(`0x1001f9d0..0x1001fabc`, string index 4257 in it), the tag; the tick literal unchanged; every other entry identical.

## On the unit

From GK31 or GK32J. Every step with Key Listen Output starting on **Phones**.
1. Install. The rebuild finishes (from GK32J the model database is the same, so maybe no rebuild), grey "GK32K".
   Phones, 1/4", XLR play.
2. Key Listen Output = Phones. Listen On on a Hard Gate (Self and Guitar): phones = the key; 1/4" and XLR normal.
   Listen Off.
3. **1/4"**, Listen On: phones and 1/4" = the key, XLR normal. Listen Off: 1/4" normal at once.
4. **XLR**: the same, XLR = the key, 1/4" normal.
5. (If possible) **Digital**.
6. Listen On with XLR, then setting -> Phones: XLR normal at once. Clear Listen.
7. Setting on XLR, power-cycle: XLR normal; Listen On: **is XLR the key?** (If only the phones: the boot send isn't
   happening; report.) Listen Off.
8. Setting on 1/4", Listen On, change Headphones Monitor: is 1/4" still the key? (If not: report; safe direction.)
9. A gate on the other path: steps 2..4 the same.
10. Regression: exclusive Listen, Clear Listen, the warning, Headphones Monitor, Volume knob, Global EQ, other Global
    Settings change as before.

| Result | Means | Next |
|---|---|---|
| 1..10 as described | routing works | done; then the code-space build |
| Freeze (rebuild or UI) | hook W's model calls at a bad time | **GK31**; report when |
| Steps 3..5 never reach the output | the value doesn't reach the DSP (hook W, the map or the control function) | report which |
| Key on an output with the setting on Phones, or the wrong output | the value mapping | **GK31 at once**; report |
| Step 7: only phones after a power-cycle | no boot send | a boot send at a stock-chosen moment |
| Step 8 loses the routing | a DSP1 rebuild resets the parameter | report (safe direction) |
| Another Global Setting misbehaves | the store-write trampoline | **GK31**; report which |

Risk: **medium**: hook W sits on the write every Global Setting passes through (the trampoline is tested in the
interpreter, stock bytes byte for byte), and it sends to the DSP for real for the first time. Recovery: **GK31**
(footswitches 6 + 12 at power-on if it hangs or won't boot, then the Line 6 Updater). Before installing other
firmware: Headphones Monitor back to 1..3.
