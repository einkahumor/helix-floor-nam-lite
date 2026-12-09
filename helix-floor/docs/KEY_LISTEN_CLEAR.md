# Clear Listen: an Action menu item that turns Key Listen Off everywhere (research, 2026-11-28)

Plan step 5 (KEY_LISTEN_PLAN.md), renamed by the owner on 2026-11-28 from "Clear All Listen" to **"Clear Listen"**:
since GK24 only one block can listen at a time, so "All" is meaningless. Pressing it turns Key Listen Off in
whichever block is listening, with no need to find that block first.
Built as test build 27 (`--clear-listen`, `floor/clear_listen_arm.py`, docs/KEY_LISTEN_TEST27.md), 2026-11-28: hook J
as proposed below (item 8, with a message "Key Listen Off"); hook I draws the slot as text (option 2), since a new
picture doesn't fit the image index (option 1 update below).

## The block Action menu (stock)

The panel opened with ACTION on a selected block: the view at `r4/r5/r7` with mode `+0x60` (1 = Action panel) and
page `+0x61`. The six buttons under the screen are slots 0..5. Every button is a **128 x 85 picture** from the
image store, icon and text included (e.g. `Button_ClearBlock` = an eraser + "Clear Block"; disabled versions are
`...Off`). The exception is slot 4, which is drawn as text: "Snapshot\nBypass" with an On / Off value.

| Item | Page / slot | Image (record index) | Drawn at | Pressed at |
|---|---|---|---|---|
| 0 | 1 / 0 | `Button_CopyBlock` 0x129 (`Off` 0x12a) | `0x280ad128` | `0x280b075e` |
| 1 | 1 / 1 | `Button_PasteBlock` 0x13c (`Off` 0x13d) | `0x280acd64` | `0x280b0806` |
| 2 | 1 / 2 | `Button_ClearBlock` 0x11a (`Off` 0x11b) | `0x280acd48` | `0x280b06c4` |
| 3 | 1 / 3 | `Button_ClearAllBlocks` 0x10f (`Off` 0x110) | `0x280acdec` | `0x280b067c` (asks "Clear all blocks?") |
| 4 | 1 / 4 | text: Snapshot Bypass On / Off | `0x280acdc4` | (the knob, not this switch) |
| 5 | 1 / 5 | `Button_AddToFavorites` 0x107 | `0x280acd16` | `0x280b05e6` |
| 6 | 2 / 0 | `Button_FactoryDefault` 0x131 | `0x280accce` | `0x280b0570` |
| 7 | 2 / 1 | `Button_UserDefault` 0x158 (`Off` 0x159) | `0x280acc82` | `0x280b04dc` (saves the user default) |
| - | **2 / 2..5** | **empty** | - | item >= 8: logs error -30 (`0x280b069c`), stays in the panel: harmless |

- **Draw:** `0x280acb44(view)`. The page count is 2 for a normal processing block. It is 1 for an empty position,
  path Input / Output and the blocks `0x28148548` flags; then the page is clamped to 0 (`0x280acbdc..0x280acbea`).
  For each of the page's slots it walks `item = page * 6 + slot` while item <= 7 (jump table at `0x280acc60`). It
  calls `0x280cdf3c(slot, 1)` (slot shown) and `0x280ccea4(slot, image record)` (the picture). The image is looked
  up through `0x2808e604` -> `0x2808af3c` -> `0x2808b334`, which streams the 48-byte record `index` from the image
  store (Entry 8 on the Floor; the pixels are in Entry 9). It always ends at `0x280accb4`
  (`movs r1, #0; mov r0, r1; bl 0x280cda90`).
- **Press:** `0x280afffc(event, view)`. A release of soft switch code 12..17 in mode 1 goes to `0x280b03dc`:
  mode = 0 (the panel will close) and `r7 = item = (code - 12) + page * 6`. Then `0x280b040a`: `cmp r7, #7;
  bhi.w 0x280b069c; tbh [pc, r7, lsl #1]` (table at `0x280b0414`). An item ends with page = 0 and
  `b 0x280b036e` (`0x280adca8(view, 1)`: redraw; mode 0 closes the panel).
- Pages: left / right only switch while in mode 1 (`0x280afcd0` page--, `0x280afde4` page 0 -> 1).
- Feedback text: the item at `0x280b055a` shows "Model settings saved as user default!" with
  `0x280cd194(text, 1000)`.

## The calls Clear Listen uses (all public, each takes HelixCore's lock itself)

The press handler runs in the UI task, not inside HelixCore, so it must use the public calls. Hook H's
lock-free internals are only safe inside notify.

- `0x28114a1c()` -> core handle.
- `0x281384b0(handle, block, buf, 0x122)`: one block's item (hook B's copy; `0x280b054e` uses it for User
  Default). It tests for a Hard Gate Mono: type 6, preset id 122, 9+ values, as in hooks B / H.
- `0x2813aab8(handle, block, param*, out*)`: the public getter. The Action panel itself calls it at `0x280ada08`
  with param `{A = -2 (-3 for position 10 of a path), B, flag 0}`. So Listen = `{A = 0xfffffffe, B = 8, flag 0}`.
  **Corrected 2026-11-29** (GK27 failed on this): this said -3 / -2 the wrong way round. The getter `0x2813ee40` and
  setter `0x2813f3f4` read A = -3 on a block as its second model; a Hard Gate has one, so the read fails.
- `0x2813abdc(handle, block, param*, value*)`: the public set (knob turns, snapshots, USB editor). It locks, sets,
  and notifies only on a real change. Hook H sees Off and does nothing.

## Proposed: hooks I (draw) and J (press), one build

**J, the press, at `0x280b040a`** (10 bytes: `cmp r7, #7; bhi.w; tbh`; stock bytes checked, nothing branches
into them) -> `movw ip; movt ip; bx ip` to the cave:
- item 8 (page 2, slot 2): Clear Listen. For every block 0..39 whose item copy is a Hard Gate Mono with 9+
  values, read Listen (`0x2813aab8`). If it's On, set Off (`0x2813abdc`, same type byte, 4 zero bytes). Then
  page = 0 and continue at `0x280b036e`, which redraws and closes the panel like every other item. There's no
  confirm dialog: it can only turn Listen Off. Optional: show "Key Listen Off" for a second, as User Default does.
- item > 8: continue at `0x280b069c` (stock).
- item 0..7: the stock `tbh`, computed in the cave (target = `0x280b0414 + 2 * table[item]`), so stock items
  are unchanged.

**I, the draw, at `0x280accb4`** (8 bytes: `movs r1, #0; mov r0, r1; bl 0x280cda90`): if page = 1 (only
possible when there are 2 pages), draw slot 2: `0x280cdf3c(2, 1)` and `0x280ccea4(2, CLEAR_LISTEN)`. Then the
stock `0x280cda90(0, 0)`, and continue at `0x280accbc`.

Cost: one more scan of up to 40 block copies per press (UI task, under the lock per call, like User Default's
copy). Nothing at boot, save or load. Hook H is untouched.

### The button's picture: open choice

1. **A new image "Clear Listen"** (recommended, looks stock): `Button_ClearBlock`'s eraser with the text
   "Clear / Listen" in the same font (and an `Off` version for later). It's added as hxtra does
   (`image_store.add_item`: two new 48-byte records after the stock 723 and the pixels appended to Entry 9; no
   stock byte moves). The new record index (723) goes into hook I. **Still to check before building:** the
   Floor's limits. Entry 9 is 10.7 MB, already past the Stomp's 8 MB read window, so the Floor's window and
   partition sizes must be read from its stream-open code. Also how the store is loaded: records are streamed
   per lookup (`0x2808b334`), so likely no RAM cost. Preview: the new picture is rendered to a PNG for the owner
   before any build.
   **Update 2026-11-28 (HX Unbound Floor's eMMC findings): appending records doesn't fit on the Floor.** Entry 8 (the
   image index: names, 723 records at `0x4538..0xccc8`, then a font table to `0xeac8`) sits in a **64 KiB**
   partition: stock 60,104 B, so only ~5.4 KB is free, and hxtra's way (a copy of the 34.7 KB record table with the
   new records) can't fit. The pixels are fine (Entry 9: +1.89 MB of 12 MiB). What's left:
   (a) repoint an existing record the Floor never draws to new pixels appended in Entry 9 (no Entry 8 growth;
   needs proof that the record is never drawn);
   (b) raise partition 8's size in the main program's partition table (there are 403 sectors between partition 8's
   data and partition 9's; untested, and their FOCUS11 wiped user IRs by overrunning a partition: high risk);
   (c) option 2 below.
2. **No new image:** draw slot 2 as text, the way Snapshot Bypass is ("Clear\nListen", no value). It doesn't
   touch the image store, but it looks like a toggle knob rather than a button.
3. A stock picture (`Button_Clear` = "Clear"). That's misleading next to Clear Block: rejected.

### Limits

- It appears only on **page 2**, and only when the Action panel is opened on a normal processing block. It
  doesn't appear on an empty position, Input / Output, or split / merge. That's fine in practice: a preset with a
  listening gate has blocks. Showing it everywhere would mean forcing 2 pages for those blocks too, where page
  2's stock items (Factory / User Default) must then stay hidden. That's a possible follow-up.
- Gates only (Hard Gate Mono): it covers every block that has Key Listen today. Compressors join when they get
  Key Listen.
- Optional later: dim it (`Off` picture) when nothing is listening.

Risk (estimate): **low to medium**. Two UI hooks; the clearing uses only the public calls the stock UI uses. A
new image adds the image-store risk (boot-time read of a grown entry). Recovery: GK24.

## All dynamics blocks, not just Hard Gate Mono (owner, 2026-11-28)

The plan is Key / sidechain on **every dynamics block, mono and stereo, except the Legacy blocks**. Clear Listen,
exclusive Listen and every other guard must cover all of them. The owner placed Clear Listen in page 2, slot 3.

Today every guard recognises a listening block by one hard-coded model: `save_guard_arm.py`
`PID, IDX, NMIN = 122, 8, 9` (Hard Gate Mono's preset id, Listen's value index, values needed). Hooks A, B, D, E and F
share it through `sg._check`; hook H has its own copy in `gate()`. The Listen index differs per model, because the
Key knobs are added after each model's own stock parameters (Listen = stock value count + 3). So a single
(id, index) pair can't cover other blocks.

**Proposed: one shared table of Listen models.** The build makes a small table in the cave, one row per model that
gets Key: `(preset id, Listen value index)`, from the same list of models the stages rewrite. Every hook (A, B,
D, E, F, H, and the new J) calls one shared routine. It finds the block's preset id in the table, checks that the
body has enough values (an old preset saved before that model had Listen is left alone), and returns the
index. Adding a model to Key then adds its row to the table, and every guard covers it with no hook changes. The
interpreter tests then run against every row, and stereo models are just more rows.

Order (one feature per build):
1. **Refactor build:** the table with Hard Gate Mono as its only row. It behaves exactly like GK24, so the GK20..GK24
   on-unit tests must all still pass. This changes code that is proven on the unit, so it gets its own build.
2. **Clear Listen** (hooks I + J), already using the table.
3. Later, each new dynamics model with Key adds a row. Its test build re-checks save / load / paste / exclusive /
   Clear Listen for that model.
