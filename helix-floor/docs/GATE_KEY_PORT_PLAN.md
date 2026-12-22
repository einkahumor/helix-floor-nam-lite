# Porting the Hard Gate key to hx-unbound-floor as a Sidechain block: plan (InputTap), 2026-12-14

For the owner's approval. Nothing is built, branched or committed. This replaces the first plan (chat, 2026-12-14:
bus peek, then key, cuts, Listen). Background: `IO_ROUTING_RESEARCH.md` (input channels, InputTap, DSP identity).

## Decisions so far (owner, 2026-12-14)

- **Sidechain is independent of Headphones Monitor** (`NAM_PHONES_MENU`): Sidechain will be the more popular
  build option. If one ever had to depend on the other, Headphones Monitor would depend on Sidechain.
  With the designs below, neither depends on the other.
- **Key list order** (stored in presets, never reordered; new sources only appended): Self, Guitar, Aux, Mic,
  Return 1..4, S/PDIF L, S/PDIF R, USB 1..8, Variax, Variax Mags.
- **Separate keyed blocks** in a new **Dynamics → Sidechain** folder, mono models listed first, then stereo. The
  stock Hard Gate stays stock (cost 115, presets untouched).

## Design

- **InputTap** gives a block its key. It's one custom DSP primitive inside the block: on DSP1 it runs the stock link
  receive of the chosen input's channel, on DSP0 the stock jack reader, chosen by the stock DSP role word
  `DM(0xc7360)`. Its input is the Key index (0 = Self: it returns at once and the block keeps its own signal).
  Nothing is consumed, so any number of keyed blocks, on either path, with different sources at once.
- **No system graph changes for the key.** No buses, no DSP0 swaps, no DSP1 members (DSP1 stays at 238, or 243
  with Headphones Monitor).
- **Hard Gate Key** is a new model: a new model id, a copy of the Hard Gate Mono composite with InputTap as member 2,
  a copy of its model blob with the Key writer, an Entry 4 model, Entry 0 rows (Table 1 cost, Table 2 name and
  category), and a browser item in the Sidechain folder, the way main adds the NAM models and their "NAM" folder.
- **Key Listen** reads DSP0's Listen feed (link channels 2 / 3) straight from DSP1's link frame in ListenOut
  (DSP1 member 238), so it needs no DSP1 receive members. That removes the reuse of Headphones Monitor's members
  199 / 200, the only reason for the old dependency.
- **Headphones Monitor "Digital In"** (later, its own step): Headphones Monitor's own receives (197..200, link
  26 / 27 = Return 3/4 today) get their channel from the Headphones Monitor setting: 34 / 35 for Digital In
  (later 42 / 43 for USB 7/8). No new members, no new DSP code, nothing shared with Listen. To be checked in
  that step's plan.

## Step 0 results (offline, 2026-12-14; nothing built)

**1. InputTap v2 (Key index in): `floor/sim_input_tap_v2_draft.py`, ALL PASS.**
- Code: 38 instructions in `0x100`'s dead code (`0x8d0a5`, room 38) + 18 in `0x209`'s (`0x8d3c1`, room 21).
  Registry row `0x2000d8` (`0x100`'s own) → `[0x100, 0x60fd4d, 0, 0, 0x611246, 0x8d0a5, 4, 0]`: the stock
  4-word DM clear (row `0x236`'s) and the link receive's control (pid 1 = state word 0 = the Key index).
- Checked: indexes -3..39 and two huge values, both DSPs, 4 cycles each (2 loud, for the Guitar input's ADC
  blend): output equals the stock reader (DSP0) / receive (DSP1) bit for bit; reader state matches; registers
  as the stock code leaves them except InputTap's scratch (R0..R5, I0, I12, M12, all of which the stock receive
  or the C code treat as scratch); writes only its output and word 1; Self writes nothing (3 instructions);
  past the list: silence. At most 315 instructions a call (Guitar on DSP0).
- Four deliberately broken copies (USB channel off by one, Guitar reader channel, Self test, list length)
  all fail.
- `0x100` and `0x209`: not used by any graph in Blob 0 or in Entries 6 / 7 (the I/O pair graphs, which do use
  `0x238f`, `0x000e`, `0x104` and `0x87`); no branch from outside into either range; not in a DSP_OPT group.

**2. ListenOut reading the link frame: `floor/sim_listen_frame_draft.py`, ALL PASS.**
- GK33's ListenOut (`stage_listen_route.SRC`) with four more instructions: `I1` = `DM(0xc74d3) + 32` (link
  channels 2 and 3, 16 words each, as the stock receive addresses them). 70 of the 72 instructions allowed
  (`0x8ea06..0x8ea4e`, `0x104` kept stock).
- Checked against GK33's ListenOut fed by the stock receive of channels 2 / 3 (what 199 / 200 did): 60 random
  cases (the phones and the 1/4", XLR, Digital reads; flags on, off, at the 0.5 edge; every Listen Output value):
  same memory and registers bit for bit (but its scratch R3, R5, I1), with I1 garbage on entry. A copy with the
  wrong offset fails.
- Same change for the step-3 ListenRead (Listen without Output).
- Still hypothesis (unit): that DSP1's frame carries channels 2 / 3 like the channels around them (0, 1, 4.. are
  received by stock members, so the transfer covers them), and that DM reads of the frame behave as the stock
  receive's PM reads (both DAGs reach all internal memory; the simulator can't tell).

**3. Sidechain folder (verified offline, stock image, main's `stage_main` tables).**
- A category's folders are data: `SUBCAT_CNT` (count per category), `SUBCAT_NAMES` (`[19][4][26]`) and one
  browser list per folder (`BLIST_PTR_TAB` / `BLIST_CNT_TAB`, index `4 * category + folder`). **At most 4 folders
  a category**, fixed by that layout.
- **Dynamics = category 3: Mono, Stereo, Legacy, one folder free** → "Sidechain" (as main's NAM = Amp's folder 2).
- Separate "Sidechain Mono" / "Sidechain Stereo" would need a fifth folder: not possible without moving those
  tables and patching their users. Not planned.

**4. Model order in the folder (inferred, strong).** The picker shows a folder's 48-byte items in list order:
stock lists are curated, not sorted (Dynamics Mono: Deluxe Comp, Red Squeeze, Kinky Comp, Ampeg Opto Comp, …,
Noise Gate, Hard Gate, Horizon Gate, …, as on the unit). So mono models first = writing their items first.
Each item has its own 26-byte name, so a mono and a stereo model can't share a name in one folder: e.g.
"Hard Gate Key" and "Hard Gate Key St" (the short name in Table 2 has 16 bytes). Confirmed on the unit by the
first build.

## The steps (each: its own branch, NAM_* flag, one unit build, recovery = DM1)

The branches stack: `floor-sidechain` from main, then `floor-key-filters`, `floor-key-listen`,
`floor-key-listen-out`. No step needs `floor-phones-monitor`. Each unit build = DM1's recipe (floor-phones-monitor
+ floor-build-tag, DM1's options) plus the step's flags, tagged; each step is also built offline on main's
defaults (no Headphones Monitor) and checked in the simulator.

| # | Flag | What it ports | Tag | Unit checks |
|---|---|---|---|---|
| 1 | `NAM_SIDECHAIN` | InputTap (Entry 2: code + row 0x100); the Dynamics → Sidechain folder; the **Hard Gate Key** model (mono): Key Self / Guitar | **SC1** | Boots, DM1 features as before. Stock Hard Gate unchanged. Sidechain folder shows Hard Gate Key. Key = Self like the stock gate; Key = Guitar on path 1 and path 2; three keyed gates on one path and on both. DSP meter cost |
| 2 | `NAM_KEY_FILTERS` (needs 1) | Key Low / High Cut on Hard Gate Key (`stage_gate_keyfilt` + `model_blob.py`, map word 23, member table) | **KF1** | GK11 checks: knobs, cuts, meter |
| 3 | `NAM_KEY_LISTEN` (needs 2) | Key Listen and **all** its guards (GK30's set: hooks A..F, H, S, the model table, Clear Listen I + J on all panels, warning K), headphones only; ListenRead reads the link frame (no DSP1 members). ARM code after segment 1 | **KL1** | GK20..GK30 checks (save, load, paste, exclusive, snapshots, Clear, warning), with and without Headphones Monitor values 4..7 |
| 4 | `NAM_KEY_LISTEN_OUT` (needs 3) | Listen Output + routing (L / F, W + B) on spare ID 118 (ID 74 is the DSP meter's), hook F chained after the meter's trampoline on `0x280941c0`; ListenOut reads the link frame (step 0, 2) | **KLO1** | GK31..GK33 checks; the DSP meter's settings still work and keep their values |

Later, each with its own short plan:
- **Hard Gate Key Stereo** and the other dynamics models (KEY_DYNAMICS_PLAN.md), each a new model in Sidechain,
  mono ones listed before stereo ones.
- **More Key sources** shown in the list (Entry 4 labels and the list length; InputTap already handles them).
- **Headphones Monitor + Digital In** (then USB 7/8): `NAM_PHONES_MENU`'s own step on floor-phones-monitor, as
  described under Design. Independent of Sidechain.
- RTA to USB 8; Send / Return to USB / Digital.

Every step also gets:
- its checks in `tests/test_floor_*.py` with main's markers, so the Pyodide builder skips the simulator and
  capstone parts; new modules in floor-web `SOURCES`, no builder option until you decide;
- a `*_TEST1.md` and a BUILD_TAG.md row on floor-build-tag;
- shared helpers (`pmap_sizes`, `tables`, `b2_paths`) moved into a neutral module, so no Sidechain stage imports
  floor-phones-monitor's files;
- the id checks against Blob 0 **and** Entries 6 / 7 for every primitive id and code range it uses.

Not ported: the nam-lite test-history flags (markers, probes, bisect parts, failed designs, 10A..12A splits),
Bus Peek, GK3's system graph swaps, `--multi`, and the change to the stock Hard Gate Mono.

## What step 1 still has to find out (offline, inside the step, before its unit build)

- How main's new-model code (`stage_main.tables`, `stage_model`) takes a non-NAM model: the composite copy goes in
  Blob 0 (`BLOB0_CAP`), the model blob in Entry 5, and the Table 1 cost. The cost starts at the stock gate's 115
  plus InputTap's worst case, rounded up with margin, and goes down after a measurement.
- The new model's preset id (main's free-id rule) and that HX Edit Unbound gets the model under EDITOR.md (a paired
  editor change, as for the NAM blocks).
- nam-lite GK presets used the stock Hard Gate with a Key parameter: they load on this build as a plain Hard Gate
  (the Key setting is dropped). Fine for test presets; say so in the test doc.

## Safety

- Flashing only from the Pi, only on your word. Before each flash I report what changed, the risk and the
  recovery build: DM1 (15f1b398) for every step.
- Headphones Monitor back to 1..3 (and, from step 4, Listen Output back to Phones) before any other firmware.
- Stock bytes are hashed before every write. `0x104`'s code stays stock (Entry 6 uses `0x104`). InputTap and
  ListenOut set every M register they use or match the stock code they jump into, and never touch I7 (the
  dispatcher's member pointer). No DM words are added to system graph members.
- No commits or pushes.

## Questions

1. **Step 1 = InputTap + Hard Gate Key together** (InputTap alone would only show that a build boots)? Recommended.
2. **Names**: folder "Sidechain"; models "Hard Gate Key" (mono) and later "Hard Gate Key St" (stereo)? Other names?
3. **Split Listen** into 3 (Listen + guards) and 4 (Output + routing)? Recommended.
4. **Local commits per step** (never pushed), or keep everything uncommitted until you ask?
5. **Tag codes** SC, KF, KL, KLO?
