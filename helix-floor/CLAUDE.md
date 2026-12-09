# Helix Floor custom firmware: working notes for Claude

Personal custom firmware for a Line 6 Helix Floor on stock **3.80.0**: the NAM A2 Lite port (this folder's
base), plus the owner's own features: the Headphones Monitor menu, the Hard Gate Mono key (Self / DI), and
Low Cut / High Cut on the key. The unit is real hardware and there is only one.

## Safety rules (always)

- **Never modify the bootloader.** Recovery: hold footswitches **6 + 12** at power-on (update mode), then Line 6
  Updater in Offline Mode with a known-good build or the stock file.
- **No RAM run on the Floor** (`../RAM_RUN.md` is Stomp-only): every test is a full install, done by the owner.
- **One feature per build.** Before the owner flashes, report what changed, the risk and the recovery build.
- Never USB-reset the device. HX Edit must be quit before anything uses USB.
- Before installing other firmware: **Headphones Monitor back to 1..3** (values 4..7 exist only in our builds).
- Never touch link port 1 or DMA channel 1 (the DSP-to-DSP link).
- Keep stock primitive 0x104's DSP code (ISA 0x8ea4e..0x8ea66) stock (precaution; GK32F kept it and still failed, so it was not the proven cause). Use only 0x8ea06..0x8ea4e of the 0x20f / 0x105 / 0x104 region.
- DSP code: set every M register you use (stock primitives change M6 / M14; GK32H). Don't add DM words to DSP1 members (one more word at a read failed with -33; GK32G).
- Check stock bytes before replacing them. Every build runs the SHARC simulator checks (the build does this).
- Never share or commit built `.hxf` / `.l6ia` files or any Line 6 data (`.gitignore` covers them).
- **Do not commit** until the owner decides between a fork and contributing upstream
  (eventually `Suddl3/hx-unbound-floor`).

## Build

From `floor/`, with the repo's venv (Python 3.9 on this Mac):

```bash
../../.venv/bin/python build_floor2.py ~/Code/Helix_Floor_v3.80.0_0x7d01f5efb.hxf <flags> --tag GKnn > ../build/build_gknn.log 2>&1
```

- About 5+ minutes (KernelCheck runs in the simulator). Run it in the background.
- Output: `build/Helix_Floor_v3.80.0_NAM2_..._TEST_<TAG>.hxf`; the log ends with `Done:` and `MD5`.
- Flags stack. The current feature chain is `--phones-menu --gate-key --bus-peek --key-filters`
  (GK11, passed on the unit 2026-11-24: the recovery build; GK6 before it). Test builds add
  `--key-listen --key-label` (GK14, passed 2026-11-24: the reference for diffs; test only, no save guard);
  `--save-guard` (GK15, partly passed 2026-11-24: ARM hooks in `floor/save_guard_arm.py`, test `floor/test_save_guard.py`;
  defaults / Favorites OK, presets still stored On); `--load-guard` (GK16, partly passed 2026-11-24, presets still load On: `floor/load_guard_arm.py`,
  test `floor/test_load_guard.py`); `--load-mark` (GK17, 2026-11-24, marker never fired: presets don't load through hook C;
  diagnostic, hook C also sets Key = DI on every Hard Gate Mono load; docs/KEY_LISTEN_TEST17.md); `--hook-probe` (GK18,
  2026-11-25 VOID: the line is formatted once at boot, so it never shows runtime writes; diagnostic, hooks A / C / B write hit letters into the Global Settings tag `GK18.....`;
  test `floor/test_probe.py`; docs/KEY_LISTEN_TEST18.md); `--save-mark` (GK19, 2026-11-25, marker never fired: preset save doesn't pass hook A; diagnostic, hook A
  also sets Key = DI on every Hard Gate Mono it packs; docs/KEY_LISTEN_TEST19.md). `--flow-guard` (GK20, PASSED 2026-11-25: presets saved with Listen On load Off, also after reboot; moving blocks doesn't change Listen;
  hook D on HelixCore's whole-flow fill, the raw images presets are really stored as: `floor/flow_guard_arm.py`,
  test `floor/test_flow_guard.py`; docs/KEY_LISTEN_TEST20.md); `--flow-load` (GK21, PASSED 2026-11-26: old presets saved On load Off; paste still keeps Listen On; hook E zeroes Listen in every
  stored image before HelixCore loads it, 0x28137f30 -> 0x28146c14; same module; docs/KEY_LISTEN_TEST21.md); `--clip-guard` (GK22, PASSED 2026-11-27: pastes Off, original and moved blocks keep Listen On; hook F zeroes Listen in the block clipboard
  core + 0x50ec right after a copy, so pastes are Off: `floor/clip_guard_arm.py`, test `floor/test_clip_guard.py`;
  docs/KEY_LISTEN_TEST22.md); `--excl-listen` (GK23, FAILED 2026-11-27, nothing happens: the edit screen's knob sets through
  0x2814b134, not the public set call 0x2813abdc that hook G wraps; next: hook H on notify 0x2813ba7c;
  Listen On on a Hard Gate sets Off on every other gate through it: `floor/excl_guard_arm.py`, test
  `floor/test_excl_guard.py`; docs/KEY_LISTEN_TEST23.md, research docs/KEY_LISTEN_EXCLUSIVE.md);
  `--excl-notify` (GK24, PASSED 2026-11-28; replaces `--excl-listen`: hook H wraps the change notify 0x2813ba7c,
  which every value change passes; Listen On on a Hard Gate sets Off on every other gate with Listen On:
  `floor/notify_guard_arm.py`, test `floor/test_notify_guard.py`; docs/KEY_LISTEN_TEST24.md); `--listen-table` (GK25, PASSED
  2026-11-28; snapshots could still turn Listen On, fixed by GK26; refactor: one Listen-model table in the cave, every hook A..F / H calls it; behaves as GK24 for Hard Gate
  Mono; new models = one row in `floor/listen_table_arm.MODELS`; test `floor/test_listen_table.py`; docs/KEY_LISTEN_TEST25.md); `--assign-guard` (GK26, PASSED 2026-11-28: hook S on the
  public set call 0x2813abdc (snapshot recall, Command Center, USB editor, pedal edit) turns a Listen On into Off before
  the stock set, so only the edit screen knob can turn Listen On: `floor/assign_guard_arm.py`, test `floor/test_assign_guard.py`;
  docs/KEY_LISTEN_TEST26.md, research docs/KEY_LISTEN_ASSIGN.md); `--clear-listen` (GK27, PARTLY PASSED 2026-11-29: right place, message shown, but Listen stayed On: param A was -3 = a block's second model; GK28 built 2026-11-29 with A = -2 and path ends 10 / 19 skipped, docs/KEY_LISTEN_TEST28.md; Action menu
  page 2 slot 3 "Clear / Listen" (text, hook I on the draw 0x280accb4) turns Listen Off in every table block (hook J on
  the press 0x280b040a, item 8): `floor/clear_listen_arm.py`, test `floor/test_clear_listen.py`; docs/KEY_LISTEN_TEST27.md); `--listen-all-panels` (GK29, PASSED 2026-11-29 (with GK28's fix): every Action panel gets page 2, so Clear Listen is also on empty / I/O / split / merge; 2 bytes at 0x280acbdc; docs/KEY_LISTEN_TEST29.md); `--listen-warn` (GK30, PASSED 2026-12-01: "Key Listen On" for 1 s about every 5 s while any Listen is On; hook K on the UI's 10 ms class-3 tick (pointer 0x280ce554, stock message countdown first): `floor/listen_warn_arm.py`, test `floor/test_listen_warn.py`; docs/KEY_LISTEN_TEST30.md); `--listen-out` (GK31, PASSED 2026-12-02: Global Setting "Key Listen Output" Phones / 1/4" / XLR / Digital on main-store ID 74, Ins/Outs page 3 knob 5; setting only, nothing reads it yet; hooks L (limits 0x2814ea2c) and F (value text 0x280941c0): `floor/listen_out_arm.py`, test `floor/test_listen_out.py`; docs/KEY_LISTEN_TEST31.md, research docs/KEY_LISTEN_OUTPUT.md); `--listen-route` (GK32, FAILED 2026-12-02: does not boot; bisect `--route-part=arm|db|dsp` = GK32A / 32B boot, 32C fails (docs/KEY_LISTEN_TEST32A.md); `dsp238|dspout` = GK32D / 32E both fail (docs/KEY_LISTEN_TEST32D.md): overwriting stock primitive 0x104's code (0x8ea4e..0x8ea66) is the likely cause; GK32F = full GK32 with ListenOut shortened to end before 0x8ea4e also FAILED (-33; docs/KEY_LISTEN_TEST32F.md); `dmonly|codeonly` = GK32G fails / 32H boots (a 2nd DM word at a read is what fails; 32H's Listen silent: M registers; docs/KEY_LISTEN_TEST32G.md); GK32I = redesign, DSP1 memory as GK31, Listen Output in one word at 0xe70c2, boots but froze in the preset rebuild (docs/KEY_LISTEN_TEST32I.md); GK32J = 32I without hook R (`nohookr`) PASSED 2026-12-04: hook R froze the rebuild (docs/KEY_LISTEN_TEST32J.md); GK32K = hook W on the settings store write 0x2814f448 instead of hook R (`storew`, `floor/listen_store_arm.py`, docs/KEY_LISTEN_TEST32K.md) PARTLY PASSED 2026-12-05: routing works, survives Headphones Monitor changes, but resets to Phones at boot (no boot send); owner wants the phones out when 1/4" / XLR is chosen; GK32L = GK32K + hook B on the boot settings init 0x28151320 (sends ID 74 once at boot; `bootw`, `LISTEN_BOOT`, docs/KEY_LISTEN_TEST32L.md) PASSED 2026-12-06 (phones-exclusive Listen dropped by the owner 2026-12-06: the key stays on the phones too); `--listen-plus` (GK33, PASSED 2026-12-06, the current reference / recovery build: the names Phones / Phones + 1/4" / Phones + XLR / Phones + Digital, hook F's slots 32 B, env `LISTEN_PLUS`; docs/KEY_LISTEN_TEST33.md); Listen also on 1/4" / XLR / Digital per Key Listen Output; phones always; DSP1 reads 123/145/167/182 -> ListenOut 0x105 (pid 2 = the setting), new HD2_AppDSP1 param `keyListenOutput` slot 55, hook R on the tick after hook K copies ID 74 to it every ~0.5 s: `floor/stage_listen_route.py`, `floor/listen_route_arm.py`, test `floor/test_listen_route_arm.py`; docs/KEY_LISTEN_TEST32.md).
  Each test flag in `build_floor2.py` has a comment naming its test doc.
- Every build gets a `--tag` (grey text on the boot screen and in Global Settings). Test builds are GK<n>.
- The build stops on any failed check. A finished log shows: `KernelCheck ... PASS`, `phones-menu: PASS`,
  `bus-peek: simulator ... PASS`, `l6ia_verify` `ALL OK`, `test_arm_guards.py` / `test_ir_title.py` `PASS`.
- The `helix-floor-build` skill holds the full build / check / test-doc routine.

## Layout

| Path | What |
|---|---|
| `floor/build_floor2.py` | the build: runs the stages in order and the checks |
| `floor/stage_*.py` | one stage per feature (`stage_gate_keyfilt.py` = Low / High Cut) |
| `floor/model_blob.py` | parses and rewrites Entry 5 model blobs; `stock_rules()` = rules all 862 stock blobs keep |
| `floor/save_guard_arm.py` | ARM hooks (Key Listen save guard); built into stage_main's seg0 cave when `SAVE_GUARD` is set |
| `floor/load_guard_arm.py` | ARM hook (Key Listen load guard, block-body unpack); seg0 cave when `LOAD_GUARD` is set |
| `floor/flow_guard_arm.py` | ARM hooks D (whole-flow fill = stored preset images, `FLOW_GUARD`) and E (stored image load, `FLOW_LOAD`) |
| `floor/clip_guard_arm.py` | ARM hook F (Key Listen guard on the block clipboard: copy / paste); `CLIP_GUARD` |
| `floor/excl_guard_arm.py` | ARM hook G (exclusive Key Listen: wraps the set-parameter call; GK23 failed, superseded); `EXCL_GUARD` |
| `floor/notify_guard_arm.py` | ARM hook H (exclusive Key Listen: wraps the change notify); `NOTIFY_GUARD` |
| `floor/assign_guard_arm.py` | ARM hook S (Key Listen assignments guard: Listen On -> Off in the public set call); `ASSIGN_GUARD` |
| `floor/clear_listen_arm.py` | ARM hooks I + J (Clear Listen: Action menu page 2 slot 3, draw + press); `CLEAR_LISTEN`; every panel 2 pages: `CLEAR_ALL_PANELS` |
| `floor/listen_warn_arm.py` | ARM hook K (recurring "Key Listen On" message; shares clear_listen_arm.scan); `LISTEN_WARN` |
| `floor/listen_route_arm.py` | ARM hook R (Key Listen Output routing: ID 74 -> HD2_AppDSP1 keyListenOutput, chained after hook K); `LISTEN_ROUTE`; froze the preset rebuild (GK32I) |
| `floor/listen_store_arm.py` | ARM hook W (the same send, from the settings store write 0x2814f448, only when ID 74 is written); `LISTEN_STORE` (GK32K); hook B (boot settings init 0x28151320, sends once at boot); `LISTEN_BOOT` (GK32L) |
| `floor/stage_listen_route.py` | DSP / Entry 4 / blob 2 part of the routing (ListenOut, the new AppDSP1 param) |
| `floor/listen_out_arm.py` | ARM hooks L + F, label, Ins/Outs layout (Key Listen Output setting, ID 74); `LISTEN_OUT` |
| `floor/listen_table_arm.py` | the Listen-model table (FIND / ZERO) every Listen hook calls; `LISTEN_TABLE`; add models in `MODELS` |
| `analysis/` | read-only analysis tools (blob dumps, build diffs, composites, disassembly); see its README. Run them with full paths (venv python + script) so the allowlist matches |
| `docs/` | findings, plans, one `*_TESTnn.md` per test build with its status on the unit |
| `build/` | build outputs and logs (ignored by git) |

Upstream tools (`patch_amp`, `l6ia_verify`, `sharc/` simulator) are in `../tools`. The SHARC disassembler
`visa_dis.py` is in `~/Code/hxtra/tools/sharc` (wrapped by `analysis/sharcdis.py`).

## Hard-won rules (read the docs before changing these areas)

- **Model blobs** (`docs/MAP_SETUP.md`): adding a tree/sub member needs map word 23 raised and the member
  table (map word 10, word 23 × 8 words) moved to the map's end (`stage_gate_keyfilt.member_table()`).
  Run `model_blob.stock_rules()` on every rewritten blob. Builds 7 to 10F broke these and lost the knobs.
- **Buses:** one reader per bus; stock never has two. Exception (GK32): bus 11 (listen) is read by the five ListenOut
  members on DSP1, but only 238 resets it (the others only read).
- **DSP1's system graph: at most 245 members** (stock 238; builds 3..11 boot at 245; build 4 at 246 and test 13
  at 248 failed at boot, "-33"). Reuse members (199/200 are the phones menu's filler) instead of appending.
- Blob 0 composite header word 1 = buffer count (all 457 stock composites).
- **Testing the DI key:** the guitar must be in **Guitar In**, not Aux. The DI key reads Guitar In.

## Next after GK32: code-space build (owner, 2026-12-01)

seg0 cave has 1,116 B left after GK33 (1,184 after GK32L, 1,584 after GK31). Before any new feature (key for other blocks, cab behaviour, extended MIDI,
HX Unbound parity), one build that only moves existing cave code / tables to a bigger home: first choice the region
after segment 1 (`0x10088a30 + 0x3008 .. 0x10092000`, as HX Unbound does; docs/UPSTREAM_HX_UNBOUND.md); alternatives:
the seemingly dead Entry 2 copy at `0x28000000..0x2807bdc0` (unverified), or moving the NAM tables (~55 KB) out of
seg0. Needs a hardware test. DSP1 graph stays at its 245 cap regardless.

## Open spec: Key Listen (GK26: Listen On can't be saved, loaded or pasted; exclusive Listen works; snapshots / footswitch / EXP can't turn it On; Clear Listen works on every Action panel (GK29); recurring "Key Listen On" warning works (GK30); Listen Output setting works (GK31, passed 2026-12-02; GK31 = reference / recovery build); routing: GK32..32F fail to boot with -33 (a 2nd DM word at a DSP1 read); GK32I redesign on test)

`docs/KEY_LISTEN_PLAN.md`. Off/On on the block only; where it plays is a Global Setting ("Phones Only" by
default, or "Multi"). It must never be able to reach a live output by accident. A preset must never be
saved with Key Listen on: an ARM save guard is a hard requirement before any non-test Listen build.
Several listening blocks add up (GK15); planned: one listener at a time + "Clear Listen" (KEY_LISTEN_PLAN.md).
