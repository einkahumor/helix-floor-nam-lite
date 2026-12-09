# Test build 26: Key Listen assignments guard (hook S)

Status: **PASSED on the unit 2026-11-28** (owner: "All pass": steps 1..6; snapshot recall leaves Listen Off, a
footswitch or EXP pedal assigned to Listen never turns it On). Now the reference / recovery build. Built 2026-11-28: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --tag GK26` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY26_TEST_GK26.hxf`, MD5
`1bbd844d40eee25042cbc7448f94fb44` (log `build/build_gk26.log`). Code: `floor/assign_guard_arm.py`, test `floor/test_assign_guard.py`. Research:
[KEY_LISTEN_ASSIGN.md](KEY_LISTEN_ASSIGN.md).

Why: GK25 on the unit, "Snapshots can change key listen". Snapshot values are stored apart from the block, so the
save guards never see them, and a snapshot recall turned Listen On. Goal: only the block edit screen's knob can turn
Listen On.

## What changed from build 25 (GK25)

Only the main program (Entry 0, ARM).

- New: **hook S** on the public set call `0x2813abdc` (the site GK23's hook G used; same 10 stock bytes, same
  trampoline). Snapshot recall, the Command Center, the USB editor and pedal edit set values through it; the block
  edit screen's knob does not (GK23). Before the stock call: if the value is non-zero and the parameter is the
  block's own Listen index (from the Listen-model table), the stock call gets Off instead. Everything else passes
  unchanged. It can only ever turn Listen Off.

## Checks (offline)

- Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, every guard
  test, the Listen-table tests).
- `test_assign_guard.py`, in the Thumb interpreter (70 cases): SET runs exactly once with the caller's handle, block
  and param reference, and its result comes back. Listen On (int, float, high byte only) on a Hard Gate Mono with 9+
  values reaches SET as Off of the same type, for any A. Off, parameters 7 / 9 / 0x108 / 0x10008, other models,
  blocks with too few values, non-block items and empty block numbers pass unchanged. With four models in the table,
  only a block's **own** Listen index is clamped. The caller's bytes are never written; registers and stack come back.
- Mutation check: a table address 4 bytes off, a max index one too low, or a max index of 1 each make the test fail.
- Offline diff against GK25: only Entry 0 differs. In the main program: the tag digit (`0x280c422f`, `0x28114f63`)
  and the 10 bytes at `0x2813abdc` (`movw / movt ip, 0x1001f57d; bx ip`). seg0 grows by 156 bytes (hook S at
  `0x1001f57c`), nothing below it changes; 2,536 bytes of cave left. Model blobs as before (861 of 862 round-trip;
  blob 2 and 863 as known).

## On the unit

Headphones on; guitar in **Guitar In**. Scratch preset with two Hard Gates.

1. Boots, grey "GK26". Knobs on any block turn as before.
2. The knob still works: gate 1 Listen On with the knob (you hear the key), then gate 2 On: gate 1 turns Off (GK24).
3. **Snapshots** (the GK25 failure): do what you did on GK25 (Listen assigned to snapshot control, a snapshot
   that stored Listen On). Recall that snapshot: Listen should stay / turn **Off** (screen shows Off, no key in the
   phones). Recall the others too. Snapshot recall should otherwise work as before (other parameters, bypass).
4. **Footswitch** (diagnostic, harmless while Listen is Phones Only): Controller Assign Listen to a footswitch,
   press it a few times. Does Listen turn On? (Report either way.)
5. **EXP pedal** (diagnostic): assign Listen to EXP 1, sweep the pedal. Does Listen turn On?
6. Quick regression: save with Listen On and reload: Off. Paste a gate with Listen On: the paste is Off.

| Result | Means | Next |
|---|---|---|
| 3 Off; 4 and 5 never turn On | live controllers also pass the public set (or don't reach Listen): the assignments guard is complete | Clear Listen |
| 3 Off; 4 or 5 turns On | live controllers set through HelixCore's internal path | GK27: clamp that path, or refuse assigning Listen |
| 3 still turns On | snapshot recall has another way in | GK25; send what you did exactly |
| Freeze on a snapshot change, a knob turn or a save | hook S | GK25 |

Risk: **low to medium.** Hook S sits on a set call that snapshot recall uses for every snapshot-controlled
parameter, but it only reads, except for Listen On; the site and trampoline are hook G's (GK23 ran on the unit
without trouble). Recovery: **GK25** (footswitches 6 + 12 at power-on if needed). Before installing other firmware:
Headphones Monitor back to 1..3.
