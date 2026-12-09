# Exclusive Listen: research (plan step 4)

Goal (KEY_LISTEN_PLAN.md, owner 2026-11-24): turning Key Listen On in a block turns it Off in every other block, so
listen signals never add up. Listen stays On while other blocks are selected. The other blocks must visibly turn
Off (screen and DSP follow), so this is done with HelixCore's own set-parameter call, not in the DSP.

Status: **research done 2026-11-27; design ready, no build yet.**

## Found (offline, stock 3.80.0)

Source files named in the firmware include `HelixCore.c`, `HelixCoreInternal.c`, `HelixCoreChangeListener.c`,
`coreParams.c`, `editInspView.c` (the block edit screen), `hf_usbEditorServiceCommands.c` (editor over USB).

- **Set a block parameter:** `0x2813abdc(core handle, block, param*, value*)` (public; 7 callers: front-panel
  views `0x280a7950`, `0x280c7d98`, `0x280db1ec` x2, `0x280b92a8` (a float input: pedal / controller?), the remote
  handler `0x280f4b64`, `0x28107460`). Special blocks (path input / output: `idx * 20 + 10` and `+ 0x13`) branch to
  `0x2813a990` / `0x2813aa24`; all others tail-call `0x28137944`.
- `0x28137944(handle, block, param*, value*)`: locks, resolves the block (`0x2813dfb8`, 8 bytes), reads the old
  value (`0x2813ee40`), sets (`0x2813f3f4(core, &block, param*, value*)`), compares old and new (`0x28143a48`) and
  only if it changed notifies (`0x2813ba7c(core, block, param*, value*)`), then unlocks.
- `0x2813ee40(core, &block, param*, out*)`: the getter. `out` = one value as in the preset body (type byte + 4
  bytes). `param*` = 9 bytes: u32 A (-3 and -2 are special), u32 B (passed on as the parameter number), u8 flag.
- The remote handler `0x280f4b64` shows the message layout: block = u32 at +0x10, param = 9 bytes at +0x14,
  value = 5 bytes at +0x1d.
- Every set from any of these callers goes through `0x28137944`. Not yet seen: whether the knob screen
  (`editInspView.c`) sets through `0x2813abdc` too (none of its functions calls it directly; likely via one of the
  view callers above), and what sets values on snapshot recall (`0x2813eff0`, `0x2813f74c` also call the getter).

## Answers (offline, 2026-11-27)

1. **Param reference** (9 bytes): u32 A, u32 B, u8 flag. Getter (`0x2813ee40` -> `0x2811ee40`) and setter
   (`0x2813f3f4` -> `0x28120ea4`) use B as the parameter number (index into the model's 0x2c-byte parameter
   records, bounds-checked against the parameter count) and the flag; A is only tested for -3 (and -2 for path
   input / output in the public wrappers). From a file / message, A is three fields (u8, u8, u16) or -2 / -3
   (`0x280a7800`). So for another gate: the same A and flag as the triggering call, B = 8 (Key Listen = value
   index 8 in the body, which hooks D / E / F zero, proven on the unit).
2. **Block numbers** are 0..39 = path x 20 + position (`0x2813e500` = n / 20; `0x2813dfb8` rejects > 39). The flow
   image does **not** carry them (items are in signal-chain order; a processing item's id at +1 is HelixCore's
   internal `core[index * 0x54 + 0x64]`). Instead: `0x281384b0(handle, block, buf, 0x122)` (hook B's block copy)
   fills one item for a block number, so every block number can be tested for a Hard Gate Mono directly.
3. **Knob turn:** the front-panel knob code `0x280a7950` (next to `editInspView.c`; called from the edit views and
   `app.c`) keeps a binding per knob (block at +0x2c, param reference at +0x30 / +0x34 / +0x38) and calls
   `0x2813abdc`. So knob turns pass the public set call.
4. **Snapshot recall** (`snapshotModel.c`, `0x280db1ec`), the USB editor (`hf_usbEditorServiceCommands.c`,
   `0x280f4b64`) and pedal edit (`fsPedalEditView.c`, `0x280b92a8`) also set through `0x2813abdc`.
   Not covered: HelixCore-internal changes that don't use the public call (controller processing around
   `0x2813eff0` / `0x2813f74c`); that is the planned assignments guard.

## Proposed design (hook G, test build 23)

Wrap the public set call `0x2813abdc` (all seven callers):

- Its first 10 bytes (`push.w {r4-r9, lr}; mov r7, r0; sub sp, #0x14; mov r0, r1`) become a jump to cave G;
  a trampoline in the cave runs those 10 bytes and continues at `0x2813abe6` (the stock call, unchanged).
- Cave G: run the stock call; if it succeeded, A is not -2 / -3, B = 8, the value is non-zero (On), and the block
  is a Hard Gate Mono with 9+ values (checked with `0x281384b0` into a stack buffer): for every other block number
  0..39 that `0x281384b0` copies as a Hard Gate Mono with 9+ values, call the stock set (trampoline) with the
  same A / flag, B = 8 and the value Off (same type byte, 4 zero bytes). Return the first call's result.
- The lock is free at that point (the stock call has returned). Blocks already Off don't change (the setter
  compares and doesn't notify). The inner calls go to the trampoline, not through G again.

Cost: on every parameter set, a few compares; only when Listen goes On, up to 40 block copies and a set per gate.
Risk: it sits on every knob turn; a fault would break parameter changes, not boot / load.

## GK23 failed: why (offline, 2026-11-27)

On the unit nothing happened (exactly as GK22, no crash). Cause: **the block edit screen doesn't use `0x2813abdc`.**
`0x280a7950` (taken for "the front-panel knob code") sits among `commandCenterModel.c` functions: it is the
Command Center, not the block edit screen. The edit screen (`editInspView.c`) sets through its own HelixCore calls:

| Call | Callers | Does |
|---|---|---|
| `0x2814b134(handle, block, param*, value*, [sp] flag)` | `editInspView.c` `0x280ab060` (knob turn, from `0x280ae6d8`), `fsPedalEditView.c` `0x280b986c` | lock, resolve (`0x2813e18c`), getter, set (`0x2814ad70` -> `0x28120ea4`), compare, **notify**, unlock |
| `0x2814aca8`, `0x2814a3dc` | `editInspView.c` `0x280afffc`, `fsPedalEditView.c` `0x280bb1e4` | lock, resolve, set, **notify**, unlock |
| `0x28138068` -> `0x2813f74c` (HelixCoreInternal.c) | `appIRInterface.c` | setter `0x2813f3f4` + **notify** in a loop (queued / controller changes) |
| `0x28137944` (from `0x2813abdc`) | the seven callers above | as before; lock only if `core+0x5332`, notify unless `core+0x5333`, resolver `0x2813e2e4` if `core+0x5331` = 1 else `0x2813dfb8`, then `0x2813e578` |

Every one of them, after a value really changed, calls **notify `0x2813ba7c(core, block, param*, new value*)`**
(HelixCore.c): it builds the change message (`0x1406`, block u32, param 9 bytes, value 5 bytes) and calls the
listener `core[0x42b8]` (the UI). So notify is the one point every change passes, with the block number, the param
reference and the new value; HelixCore's lock is in whatever state the caller holds it (don't lock again).

Parameter number confirmed offline: the inner getter `0x2811ee40` indexes the block's value records with B
(record = base + B * 0x2c, type at +0x4c, value at +0x50, bounds-checked against the count at +0x3c): 0-based, in
the same order as the stored values, so Key Listen = B 8 (Entry 4 "slot 9" is 1-based).

Notify's first 10 bytes: `push.w {r4-r8, lr}; mov r5, r0; add.w r0, r0, #0x4000` (no pc-relative code; nothing
branches into `0x2813ba7e..0x2813ba86`; seven `bl` callers to the start). Resume at `0x2813ba86`.

## Proposed: hook H on notify (test build 24, replaces hook G)

- Site `0x2813ba7c` -> cave H; a trampoline runs the 10 stock bytes and continues at `0x2813ba86`.
- H: run the stock notify first (the UI learns "this gate: Listen On"); keep its result. Then, if B = 8, the new value
  is non-zero and this block is a Hard Gate Mono with 9+ values: for each other block 0..39 that is one too, with
  Listen On (getter), set Off with the setter `0x2813f3f4` and notify through the trampoline (not through H), so
  the screen and the DSP follow. Return the first result.
- Block test without HelixCore's lock: resolve as `0x28137944` does, then `0x2814019c(core, &res, buf)` (the
  lock-free inside of hook B's copy; hook B's zeroing is not in it).
- Covers the edit screen, the public call, pedal edit and the controller loop `0x2813f74c` (so a footswitch /
  controller that turns Listen On would also turn the others Off; still to be tested). It can only ever turn
  Listen **Off**.

## Still open

- B = 8 for Key Listen is inferred (body value index 8 = Listen is proven; body order = parameter order is how
  the item writer works). If wrong, hook G never fires (Listen just doesn't become exclusive): safe.
- Listen switched by a controller / footswitch assignment bypasses the public call (assignments guard, later).
