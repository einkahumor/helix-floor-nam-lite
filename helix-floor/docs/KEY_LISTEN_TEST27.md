# Test build 27: Clear Listen (Action menu, hooks I + J)

Status: **PARTLY PASSED on the unit 2026-11-29** (owner: the action is where it was supposed to go; it does display the message; it does **not** turn Listen Off on a Hard Gate with Listen On). Cause: param A = -3 (the getter reads the block's second model and fails); fixed in GK28 ([KEY_LISTEN_TEST28.md](KEY_LISTEN_TEST28.md)). The owner asked for the Clear Block eraser picture instead of the text. Built 2026-11-28. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --save-guard --load-guard --flow-guard --flow-load --clip-guard --excl-notify --listen-table
--assign-guard --clear-listen --tag GK27` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY27_TEST_GK27.hxf`,
MD5 `7c016bb4f6cdd3e0dabb7440d2361d0a` (log `build/build_gk27.log`). Code: `floor/clear_listen_arm.py`, test `floor/test_clear_listen.py`.
Research: [KEY_LISTEN_CLEAR.md](KEY_LISTEN_CLEAR.md).

Why: plan step 5 (owner, 2026-11-28): an Action menu item, page 2, slot 3, "Clear Listen", that turns Key Listen Off
in whichever block is listening, without having to find that block.

## What changed from build 26 (GK26)

Only the main program (Entry 0, ARM).

- New: **hook I** on the Action panel's draw (`0x280accb4`, the 8 bytes every page ends with). On page 2 it draws
  slot 3 as text, **"Clear / Listen"**, with the same calls and colours stock uses for Snapshot Bypass on page 1.
  No picture: the image store's index has no room for a new one (KEY_LISTEN_CLEAR.md); a picture can come with
  the Listen graphics step.
- New: **hook J** on the Action panel's press (`0x280b040a`, the item dispatch). Items 0..7 go exactly where stock
  sends them. Item 8 (page 2, slot 3) is Clear Listen: every block with a row in the Listen-model table whose
  Listen reads On is set Off through the public set call (the same calls the panel and snapshots use). Then the
  message "Key Listen Off" for a second, and the panel closes, as Save User Default does. It can only turn Listen
  Off. Items 9..11 (page 2, slots 4..6) stay empty and do what stock does.

## Checks (offline)

- Every build check passes (KernelCheck, phones-menu, bus-peek, key-listen simulator, relocation, ALL OK, every guard
  test, the Listen-table tests, the assignments guard).
- `test_clear_listen.py`, in the Thumb interpreter (23 cases): the draw on page 2 makes Snapshot Bypass's nine calls
  for slot 2 in stock order (label "Clear\nListen", empty value, ring 0, stock colours), then the stock end call; on
  any other page only the stock end call. The press: items 0..7 reach the stock targets, 9.. the stock error path,
  registers unchanged. Item 8 reads Listen only in blocks with a table row (by their own index; A = -3), sets only
  the On ones to Off of the same type, leaves non-Listen blocks, failed reads and Off blocks alone, shows the message
  once, and continues at `0x280b0568` with r4..r11 and sp restored; calls run on an 8-byte-aligned stack. Four
  models in the table: each block's own index.
- Mutation check: item number, param A, slot, page offset, block count, a swapped stock item, the continue
  address, the label, a colour or the message time each make the test fail.
- Offline diff against GK26: only Entry 0 differs. In the main program: the tag digit (`0x280c422f`, `0x28114f63`),
  the 8 bytes at `0x280accb4` (`ldr.w pc, [pc]; .word 0x1001f619`) and the 10 bytes at `0x280b040a`
  (`movw / movt ip, 0x1001f6d9; bx ip`). seg0 grows by 476 bytes (hooks I + J at `0x1001f618`), nothing below it
  changes; 2,060 bytes of cave left. Model blobs as before (861 of 862 round-trip; blob 2 and 863 as known).

## On the unit

Headphones on; guitar in **Guitar In**. Scratch preset with two Hard Gates (and some other blocks).

1. Boots, grey "GK27". Knobs on any block turn as before.
2. **Page 1 unchanged:** select a block, ACTION. Copy / Paste / Clear Block / Clear All Blocks / Snapshot Bypass /
   Favorites look and work as before.
3. **Page 2:** go right. Factory Default and Save User Default as before; slot 3 shows the text **Clear / Listen**
   (looks like the Snapshot Bypass knob, no value). Slots 4..6 empty. Go back left: no "Clear Listen" text left on
   page 1.
4. **Clear Listen:** gate 1 Listen On with the knob (you hear the key). Select any *other* block (not a gate),
   ACTION, page 2, press slot 3 (the way you press Save User Default in slot 2). "Key Listen Off" for a second, the panel closes; gate 1 shows Listen
   Off and the phones are back to normal.
5. Clear Listen with nothing listening: same message, nothing changes.
6. Press the empty slots 4..6 on page 2: nothing happens (stock).
7. Quick regression: Save User Default (page 2, slot 2) still saves; exclusive Listen (gate 2 On turns gate 1 Off)
   still works; a snapshot recall still leaves Listen Off.
8. The Action panel on an empty position and on Input / Output (one page): no page 2, no Clear Listen (expected).

| Result | Means | Next |
|---|---|---|
| 1..8 as described | Clear Listen works | Listen graphics |
| 3 shows nothing in slot 3 | hook I not reached or the text widget needs more set-up | GK26; report what page 2 shows |
| 3 text stays on page 1 / other screens | widget not cleared there | GK26; report where |
| 4: panel closes, Listen stays On | the set doesn't reach it | GK26 |
| Freeze or reboot on ACTION, page change or a press | hook I or J | GK26 |

Risk: **low to medium.** Two UI hooks in the block Action panel only (draw and press); the clearing uses public
calls the stock panel already makes, in the UI task. Nothing at boot, save or load; audio paths untouched.
Recovery: **GK26** (footswitches 6 + 12 at power-on if needed). Before installing other firmware: Headphones Monitor
back to 1..3.
