# Test build 32I: Key Listen Output routing, redesigned (DSP1 memory as GK31)

Status: **on the unit 2026-12-03: boots but stalls at "rebuilding preset 263"** (owner). In the owner's backup of
2026-11-15 (older than the unit's presets): overall index 263 (0-based) = USER 1 slot 8 (02D), empty then; index 262 =
USER 1 slot 7 (02C) "Haelsaeri NAM" (Hard Gate, FX Loop 1, Panama Red, Cab, Polyphonic Downtune, ...). It froze there
(owner: "Rebuilding preset 263 of 1024"); back on GK31. The owner's USER 1 export of 2026-12-03 (`build/USER 1 export
202612031759.hls`): index 263 (0-based) = USER 1 02D **"Haelsaeri Gate"**, made after 2026-11-15. It is the **first
preset in rebuild order (FACTORY 1, FACTORY 2, USER 1 ...) with a Hard Gate on DSP1** (dsp1 block1, enabled; also a
bypassed Hard Gate on dsp0). HX Edit's export carries only stock parameters (no Key / Key Listen / filters), so it
can't show whether Listen was saved On. Open: whether the freeze is the preset's content (a gate on DSP1 with GK32I's
DSP code) or timing (hook R's calls during the rebuild); 32B had the same model database and booted. Key Listen Output was on Phones (owner, 2026-12-03), but hook R still takes the settings lock and walks HD2_AppDSP1's parameters every ~0.5 s (it only skips the send); 32A ran hook R without a database change, so without a rebuild. GK32J = 32I without hook R ([KEY_LISTEN_TEST32J.md](KEY_LISTEN_TEST32J.md)) PASSED 2026-12-04: **hook R was the cause**.

Why: the bisect found two faults in GK32's DSP part ([KEY_LISTEN_TEST32G.md](KEY_LISTEN_TEST32G.md)):
1. **A second DM word at a DSP1 read doesn't boot** ("-33"): 32G (GK31 + only 238 / row 0x105 at 2 words) failed. GK32
   gave five reads 2 words each, to hold the Listen Output value.
2. **ListenOut assumed modifier registers M6 / M14 = 1** (GK32F's shortened code); stock primitives change them, so
   on 32H (the code alone, which boots) Listen did nothing. The simulator had preset them; it now starts with every
   M register dirty and, run on 32H's code, fails it (it passed it before).

Redesign (`floor/stage_listen_route.py`; the 32D..32H parts are kept in `stage_listen_route_gk32h.py`):
- **No DM change at all**: row 0x105 keeps 1 DM word and the stock read's init; Blob 0 changes only the four output
  reads' type (stock read -> ListenOut). DSP1's memory sums are identical to GK31's.
- **The Listen Output value lives in one word**, `0xe70c2` (word 0 of mono bus 11: no graph uses mono buses 9..11,
  nothing refers to them; the build checks no member uses mono bus 11). Our control function (pid 2) writes it; the
  four reads compare against it. All four get the same value anyway (Key Listen Output is one setting).
- **ListenOut sets every modifier it uses** (M1, M2, M12), as GK31's ListenRead did.
- Kept from before: 0x104's code stock (`0x8ea4e..`), ListenWrite unchanged; the model-database part (as 32B, which
  booted) and hook R (as 32A, which booted, now with the real parameter index).

Command (from `floor/`): as GK32, `--tag GK32I` (no `--route-part`).

| Build | File (`build/`) | MD5 | Log |
|---|---|---|---|
| GK32I | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32_TEST_GK32I.hxf` | `971dc55b84c6f0ff76f93d7eb4d819b4` | `build_gk32i.log` |

Checks: every build check passes (KernelCheck, relocation, `ALL OK`, every guard test, hook R 23 cases); SHARC
simulator 357 cases with all M registers dirty (every output read x Listen Output value x flags, the phones'
hand-over, two blocks with ListenWrite, control); 862 of 862 model blobs round-trip. Offline diff against GK31:
Entry 2 PM `0x8ea16..0x8ea47` (ListenOut, control) and row 0x105's control word only; Blob 0 the type of members
123 / 145 / 167 / 182 only; blob 2 (the map, as 32B); Entry 4 (the parameter); Entry 0 (hook R, the tag).

Not yet proven on the unit: hook R actually sending the value (32A sent nothing); whether a DSP1 rebuild
(Headphones Monitor change) resets the word to Phones (the map's init record writes 1; hook R only resends on a change
of the setting: then routing falls back to Phones only, the safe direction; step 8).

## On the unit

GK31 checked (owner, 2026-12-03): Listen works there, so step 2 is a real test of ListenOut.
Then the GK32 test ([KEY_LISTEN_TEST32.md](KEY_LISTEN_TEST32.md), "On the unit") with this build:
1. Boots, grey "GK32I". Preset plays on phones, 1/4", XLR.
2. Key Listen Output = **Phones**. Listen On on a Hard Gate (Self and Guitar): phones = the key (**this failed on 32H**);
   1/4" and XLR normal. Listen Off.
3. **1/4"**, wait a second, Listen On: phones and 1/4" = the key, XLR normal. Listen Off: 1/4" normal at once.
4. **XLR**: the same, XLR = the key, 1/4" normal.
5. (If possible) **Digital**.
6. Listen On with XLR, then setting -> Phones: XLR normal within about half a second. Clear Listen.
7. Setting on XLR, power-cycle: XLR normal; Listen On: XLR = the key. Listen Off.
8. Setting on 1/4", Listen On, change Headphones Monitor: is 1/4" still the key? (If not: report; safe direction.)
9. A gate on the other path: steps 2..4 the same.
10. Regression: exclusive Listen, Clear Listen, the warning, Headphones Monitor, Volume knob, Global EQ.

| Result | Means | Next |
|---|---|---|
| 1..10 as described | routing works | done; then the code-space build |
| Doesn't boot | something else in the DSP part (the type change at the four reads, or the word) | GK31; bisect |
| Step 2 silent again | ListenOut's phones path still wrong on the unit | GK31; compare with GK31's Listen result |
| Steps 3..5 never reach the output | the value doesn't reach the word (hook R, the map, or the control function) | report which |
| Key on an output with the setting on Phones, or the wrong output | the value mapping | **GK31 at once**; report |
| Step 8 loses the routing | a DSP1 rebuild resets the word | report (safe direction) |
| UI freeze | hook R's calls | GK31 |

Risk: **medium-high**: first change to the main-output reads (their type), and hook R sends for real for the first
time. Recovery: **GK31** (footswitches 6 + 12 at power-on if it won't boot, then the Line 6 Updater). Before
installing other firmware: Headphones Monitor back to 1..3.
