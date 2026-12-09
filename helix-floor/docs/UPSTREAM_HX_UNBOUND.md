# HX Unbound: contribution guidelines and roadblocks for our work (research, 2026-11-28)

Read-only research for the owner: the three repositories under github.com/Suddl3, what they ask of contributors, and
what stands between our Floor work (Headphones Monitor menu, Hard Gate Mono Key / Key filters / Key Listen and its
guards) and a contribution to HX Unbound Floor. Nothing was committed, pushed or posted. Repositories read at:
hx-unbound `34cc9c4` (2026-11-27), hx-unbound-floor `d9a65be` (2026-11-27), hx-unbound-editor `785b751` (2026-11-09).

## The three repositories

| Repository | What it is | Maintainers |
|---|---|---|
| [hx-unbound](https://github.com/Suddl3/hx-unbound) | Community hub: project directory (`PROJECTS.md`), `RADAR.md` ("who else is working on what we're working on", checked before starting a feature), a Discord (channels start-here, projects, development, testing-and-help, general, repo-updates). No code. | Suddl3 |
| [hx-unbound-floor](https://github.com/Suddl3/hx-unbound-floor) | The Floor firmware. Standalone repository with the imported history of savedadodo's Floor port (**our base `ad69ec4` is in its history**), plus many features since: PAIR kernel, NAM cost 3250, DSP meter, screen mirror with live dev mode, Focus View + eMMC picture store, NAM Pedal, real-gear names, boot splash, DSP rewrites, editor info command 0x4f, a browser builder (Pyodide). | Suddl3 and savedadodo |
| [hx-unbound-editor](https://github.com/Suddl3/hx-unbound-editor) | Independent preset editor and NAM capture librarian (Python server + browser UI + Rust USB bridge on vendored TonePush crates). "Experimental source preview for Windows." | Suddl3 |

The maintained editor *paired* with the firmware is not hx-unbound-editor but **HX Edit Unbound**
(github.com/Suddl3/hx-edit-unbound, a fork of Line 6's HX Edit 3.82, Windows). `EDITOR.md` in the firmware repo is
the pairing contract.

## What hx-unbound-floor asks of contributions (CONTRIBUTING.md, ROADMAP.md, PR history)

- **Branch + pull request into `main`; the other maintainer reviews before merge.**
- **One feature or fix per PR**, with **what was tested and how**: on a unit (which unit, which build, MD5, how
  long), offline (simulator, emulator, tests), or not at all. Their PRs (e.g. #20) separate "Emulator",
  "On the Floor, installed (build name)", soak tests (e.g. 120 min, 0 freezes), and "RAM only" results.
  Their rule from issue #10: **"our Floor only gets an image whose code already ran on yours"**.
- **Keep changes to upstream files small and separate; new Floor work under `helix-floor/` or in new files**, so
  merging from upstream stays easy. Fixes the plain Floor port can use go to savedadodo/helix-floor-nam-lite too.
- **Never commit** `.hxf` or anything built from one, Line 6 code/data copied out of the firmware (notes and patches
  carry addresses, sizes and our own code only), captures, IRs, presets, backups, keys.
- Results are labelled **verified on the unit / verified offline / hypothesis**.
- Credit by GitHub handle; GPL-3.0-or-later throughout.
- Tests: `pytest -m "not slow and not firmware"`, `pytest -m slow`; the Floor's own checks in
  `helix-floor/floor/` may be scripts (`python test_x.py`). README: **Python 3.10+** (we build with 3.9 here).
- Recovery must be rehearsed; never power off during a write; back up presets; record MD5 + tests.
- Feature switches are **environment variables `NAM_*`** read by `build_floor2.py` / `stage_main.py`
  (`NAM_PEDAL`, `NAM_SPLASH`, `NAM_DSP_OPT`, `NAM_NAMES`...); `--flags` are kept for experiments (`--e555`, `--diag`).
  User-facing options are also **toggles in the browser builder** (`floor-web/`), whose `SOURCES` list must name
  every module the build imports (`tests/test_floor_web_build.py` enforces it).
- `EDITOR.md`: **changes to model IDs, parameter types/order, capture format or DSP variants need a paired
  editor change and explicit compatibility evidence.**
- ROADMAP Phase 2 lists "**Settings pages** for features that need them (HXtra's virtual settings are the model)":
  not started. Our Listen Output Global Setting would be a natural first user.

## Foreseeable roadblocks for Hard Gate Mono + Headphones Monitor

Ranked, worst first.

1. **Code space in the main program (seg0 cave).** Our builds have 2,692 bytes left in the seg0 cave
   (`0x10011870..0x10020000`). Their FINDINGS record the cave at **16 bytes left** with mirror + meter, and their
   `stage_main.py` already moves newer modules (Focus View reader, clock-stop wrappers, mirror with NAM Pedal,
   unbound info) **after segment 1** (`0x10088a30 + 0x3008 .. 0x10092000`, via `focus_emmc.append_to_seg1`).
   Our Headphones Monitor names, guard hooks A..F/H, the model table and later Clear Listen (~1.3 KB today) will
   not fit in seg0 next to their features. They need to go through their after-segment-1 allocator, or a
   shared allocator, and be re-tested.
2. **Their `stage_main.py` and `build_floor2.py` changed a lot since our base** (260 and 33 changed lines vs
   `ad69ec4`); ours changed too. Our features hook into `stage_main` (cave `put`, verify tuple) and
   `build_floor2.py` (flags, stage order, output names). Expect a manual rebase, not a clean merge. Their
   style: env-var switches, not `--flags`, and test-build naming (`_GATEKEYnn_TEST`, `--tag GKnn`) doesn't belong
   upstream.
3. **One feature per PR**: our chain is several features with dependencies. A natural split:
   (a) Headphones Monitor values 4..7 (`--phones-menu`, passed GK5/GK6);
   (b) bus Peek / Overwrite primitives (`--bus-peek`, the base of the DI key);
   (c) Hard Gate Mono Key Self / Guitar (`--gate-key`, `--key-label`);
   (d) Key Low / High Cut (`--key-filters`);
   (e) Key Listen + every guard (save, load, paste, user default, exclusive, model table, Clear Listen,
   Listen Output). Listen can't be split from its guards: the owner's rule is that Listen never ships without
   them.
   Each needs its own on-unit evidence on **their** `main` with **their** default options, not on our base.
4. **Editor contract.** Our Hard Gate Mono gains four parameters (Key, Key Low Cut, Key High Cut, Key Listen)
   and Headphones Monitor gains values 4..7. Under `EDITOR.md` that needs a paired HX Edit Unbound change.
   Stock HX Edit already drops our added knobs on `.hlx` export (found 2026-11-25). The owner doesn't use HX Edit,
   but the maintainers do: expect to be asked for at least a statement of what HX Edit does with these presets,
   or a matching HX Edit Unbound change. (Later, the same for every dynamics model.)
5. **DSP-side overlaps to re-check on their main:**
   - our bus primitives / ListenWrite / ListenRead live in the code of unused primitives `0x20f / 0x105 / 0x104`
     (ISA `0x8ea06..0x8ea66`) and the Peek / Overwrite records;
   - their NAM Pedal / PAIR layout and DSP rewrites (`NAM_DSP_OPT`, 26 groups at VISA `0x1268xx..0x1844xx`,
     each range checked by SHA-256 before writing) don't touch those ranges, but `UNUSED_SHARC_PRIMS` in
     `tools/patch_amp.py` is a shared pool that NAM uses for its kernel hook: check the pick can't land on ours;
   - DSP1 system graph: stock 238 members; our DI key appends 243/244 (build 3) and Key Listen reuses
     199/200 (GK14), so our builds sit at **245, the cap** (246 and 248 failed to boot with "-33"). Confirm none
     of their features adds DSP1 system-graph members: any that does collides with ours.
   - DSP heaps: DSP1 had 31 DM spare before Listen (we use 3); DSP0 had 0.
6. **Tests at build time.** Our build runs the Thumb-interpreter guard tests (capstone) and SHARC simulator
   checks. Their browser builder runs the build in Pyodide **without the simulator and with capstone stubbed**,
   so our build-time test runs must be skipped there and the tests moved to pytest (marked like theirs) for CI.
7. **Python 3.9 vs 3.10+**: our code runs on 3.9; nothing found that breaks on 3.10+, but their CI is 3.10+.
8. **Partition sizes.** They lost user IRs once (FOCUS11 wrote past partition 9: the Updater doesn't check
   sizes) and added `floor/partition_guard.py` (the build refuses an entry bigger than its partition). Our base
   doesn't have that guard; our entries grow (Entry 5 blobs, Entry 0) but stay small. On their main the guard
   covers us; any image-store change (Clear Listen picture) must respect it.

### Opportunities found while reading

- **Live dev mode (their FINDINGS 2026-11-14):** with the screen-mirror build, editor command 0x50 can poke bytes
  into RAM (local SRAM, AHB SRAM, SDRAM) and call Thumb code there; bulk upload ~157 KB/s; "gone at the next
  restart". That's a way to test ARM-side changes such as Clear Listen without an install. It doesn't change our
  "no RAM run on the Floor" rule for full builds (SHARC changes still need an install: their live DSP reboot
  freezes the ARM). It's a project decision whether to adopt it.
- **Image store limits on the Floor, measured by them:** Entry 8 (image index) partition 64 KiB, stock 60,104 B
  (**+5.4 KB** room); Entry 9 (pixels) 12 MiB, stock 10.69 MB (**+1.89 MB**). See KEY_LISTEN_CLEAR.md for what
  that means for a Clear Listen button image.
- Their Focus View hooks already draw over block frames (48 x 48 and the 52 x 68 move frame): the place to start
  for the planned "Listen shows on the block" graphics.
- Coordination: hx-unbound `RADAR.md` + Discord **#development** is where to announce the Hard Gate / Key work
  before starting a PR, so nobody duplicates it.

## HX Unbound Editor on Mac / Linux

**Not inherently Windows-only.** No one has done the port yet; the README says "Requires Windows". Findings:

| Part | Cross-platform? | What blocks Mac / Linux today |
|---|---|---|
| Rust USB bridge `floor-session` (`floor-editor` binary) | **Yes.** Built with cargo; uses vendored TonePush crates `hx-usb` (on `nusb` 0.2, pure Rust: Windows, macOS, Linux, Android), `hx-proto`, `hx-catalog` | Only the Python side hard-codes the `.exe` name (`floor_control_session.py`: `build/floor-session/target/release/floor-editor.exe`) |
| Device reader | TonePush **0.12.1 has macOS universal and Linux builds** (dmg, tar.gz, AppImage, deb, rpm, flatpak) | `floor_live_editor.py` hard-codes `build/floor-reader/tonepush.exe` and pins **one SHA-256 (the Windows exe)**: needs a per-platform name + hash |
| Process launch | Python `subprocess` | `creationflags=subprocess.CREATE_NO_WINDOW` in 6 calls: that attribute **doesn't exist off Windows** (AttributeError); one file already uses `getattr(subprocess, "CREATE_NO_WINDOW", 0)`, the fix pattern |
| Stock model browser / art | TonePush's `hx-catalog` already looks in `/Applications/Line6/HX Edit.app/Contents/Resources` (and `~/Applications/...`), `HX_EDIT_RESOURCES`, and can extract from the HX Edit **dmg installer** (the Linux route) | `floor_visual_catalog.py` only looks in `%ProgramFiles(x86)%\Line6\HX Edit\res`; the Mac bundle's layout of `res` needs checking (HX Edit isn't installed on this Mac) |
| Launch / stop | | `Launch HX Unbound.ps1` / `Stop HX Unbound.ps1` (PowerShell, Windows paths `.venv\Scripts\python.exe`): needs a shell or Python launcher |
| Browser | `webbrowser.open` fallback is portable | Prefers `msedge.exe` under Program Files; harmless elsewhere |
| NAM converter (`vendor/nam/tools`) | Pure Python (struct/json/math) | none |
| Front end (`design/*.js`, HTML) | Browser | none |

Platform risks beyond code: USB access (macOS: quit HX Edit so its driver lets go of the interface, as on Windows;
Linux: a udev rule for Line 6's vendor id); every device-level result so far is from Windows + one Floor (their
STATUS lists USB sequences that froze the panel), so a Mac/Linux port needs its own supervised device testing; the
stock catalog on Linux needs an HX Edit installer to extract from. CONTRIBUTING asks bug reports for Windows/Python
versions; a port PR should say what was tested on which OS. The editor's offline checks
(`scripts/check_package.py`, `scripts/verify_offline.py`) need Python 3.11+ and Node.js and run without a device:
the first thing to try on a Mac.
