# Key Listen assignments guard (research, 2026-11-28)

GK25 on the unit (2026-11-28), owner: "Snapshots can change key listen". The plan's assignments guard
(KEY_LISTEN_PLAN.md), moved ahead of Clear Listen by the owner the same day. Goal: **only the block edit screen's
knob can turn Key Listen On.** Snapshots, controllers, the Command Center and the USB editor can't.

## Why the save guards don't cover it

Snapshot values and controller ranges are stored apart from the block body: preset key 4 (controller entries:
controller, min, max) and key 10 (8 snapshots of `[flag, slot, raw value]`) (KEY_LISTEN_SAVE_GUARD.md). Hooks
A..F zero Listen in the block body only. On recall, the app's snapshot model sets each snapshot-controlled
parameter live, so a stored On comes back.

## Who sets a block value, and through what (stock 3.80.0, offline)

| Caller | Set call | Turns Listen On today? | GK26 |
|---|---|---|---|
| Block edit screen knob (`editInspView.c` `0x280ab060`), pedal edit knob (`fsPedalEditView.c` `0x280b986c`) | `0x2814b134` -> `0x2814ad70` -> `0x28120ea4` | yes (wanted) | unchanged |
| Edit screen press / reset (`0x280afffc`, `0x280bb1e4`) | `0x2814aca8`, `0x2814a3dc` | to the default (Off) | unchanged |
| **Snapshot recall** (`snapshotModel.c` `0x280db1ec`: the per-snapshot value at `0x280db5a4`, a controller-computed value at `0x280db830`) | public set `0x2813abdc` | **yes (GK25 report)** | **hook S: Off** |
| Command Center (`0x280a7950`), USB editor (`0x280f4b64`), pedal edit (`0x280b92a8`) | public set `0x2813abdc` | possible | hook S: Off |
| Path input loop `0x28138068` -> `0x2813f74c` (param 6 of path input blocks, A = -2) | setter `0x2813f3f4` | no (not a dynamics block) | — |
| Live controller movement (EXP pedal, footswitch toggling a parameter, MIDI CC) | not found yet: the app's `controllersModel.c` doesn't call the public set; HelixCore's internal sets (`0x2813eff0`, `0x28144f50`, `0x28142b0c`, ...) are the candidates | no (GK26 on the unit: a footswitch or EXP pedal assigned to Listen never turned it On) | covered |

The snapshot recall reads each entry of the app's controller list (0x48-byte entries; block at +0x2c, the 9-byte param
reference at +0x30) and calls the public set with it. Both of its set calls go through hook S.

## Hook S (GK26, `floor/assign_guard_arm.py`)

The public set call's start (GK23's hook G site, the same 10 stock bytes and trampoline): before the stock call,
if the value is non-zero and the param is the block's own Listen index (block copy + the Listen-model table), the
stock call gets a local Off value instead. Everything else passes unchanged. It can only ever turn Listen Off, and
covers every model with a row in the table.

Side effects: a snapshot-controlled Listen comes back Off on every recall, whatever the snapshot stored; HX Edit
can't turn Listen On (owner: HX Edit doesn't matter). Exclusive Listen (hook H) sees no On from these callers.

## Result

GK26 PASSED on the unit 2026-11-28 ("All pass"): snapshot recall leaves Listen Off; a footswitch or EXP pedal
assigned to Listen never turns it On. MIDI CC was not tested separately.

## Optional later

- Refuse the assignment in `controllersModel.c` (`0x280a83dc` / `0x280a8730` / `0x280a8d68`, 64 entries
  of 0x48 bytes, "Too many controller assignments!" at `0x280a83b8`) so Listen can't be assigned at all.
- Refusing the assignment would also be the friendlier UI ("Can't assign Key Listen!"), but hook S alone already
  makes snapshot assignments harmless.
