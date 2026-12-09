# Menu build plan: Return 3/4 as Headphones Monitor options

Status: **PASSED on the unit 2026-11-16** (results at the end). `build_floor2.py <stock> --phones-menu` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU.hxf` (MD5 `98365b6c4fcc546faa2e3df2830f8cc4`).
Code: `floor/stage_phones_menu.py`, `floor/phones_menu_arm.py` (+ a `PHONES_MENU` hook in
`stage_main.py`), `floor/test_phones_menu.py`. All build checks pass; the packed file decodes as
planned and its map gives the truth table below for 1..7; the default build is still `d44f6168…`.
Note: in the NAM build the Entry 5 directory sits after blob 2, so the in-place blob-2 rebuild also
moves the directory and the header's offsets (handled and checked).

Builds on test build 2 ([PHONES_RET34_TEST2.md](PHONES_RET34_TEST2.md), passed on the
unit 2026-11-16). Background: [HEADPHONES.md](HEADPHONES.md).

## What you get

Global Settings > Ins/Outs > Headphones Monitor (setting ID 158, `phonesSelect`):

| Value | Name on the unit (proposed, max 19 chars) | Headphones hear |
|---|---|---|
| 1 | Multi | stock |
| 2 | 1/4" | stock |
| 3 | XLR | stock |
| 4 | Multi+Ret 3/4 | 1/4" + XLR + digital + Return 3/4 |
| 5 | 1/4"+Ret 3/4 | 1/4" + Return 3/4 |
| 6 | XLR+Ret 3/4 | XLR + Return 3/4 |
| 7 | Return 3/4 | Return 3/4 only |

Values 1..3 behave exactly as stock (checked offline, below). Return 3/4 stays audible with the tuner
on (test 2). **Before going back to stock firmware, set Headphones Monitor to 1, 2 or 3.**

## How it works

Headphones Monitor only switches root parameter ports of DSP1's system graph, i.e. which members
run. Stock: port 36 enables the 1/4" region's write into headphone bus 10, port 39 the XLR region's,
42 the digital regions', 45 the headphone gains' (all from member connection records). Test 2's
always-on Return 3/4 write (member 201) gets a new **port 48**, and the parameter map computes:

| Port | On for values | Stock |
|---|---|---|
| 36 (1/4" -> bus 10) | 1, 2, 4, 5 | 1, 2 |
| 39 (XLR -> bus 10) | 1, 3, 4, 6 | 1, 3 |
| 42 (digital -> bus 10) | 1, 4 | 1 |
| 45 (headphone gains) | 1, 4 | 1 |
| **48 (Return 3/4 -> bus 10)** | 4, 5, 6, 7 | (new) |

## Changes, by place

### 1. Blob 0 (DSP1 system graph `0x600001`): as test 2, plus

- Root parameter count (header word 0) 48 -> 49, so port 48 exists.
- Member 201 (the Return 3/4 bus write) gets a connection record binding it to port 48, copied
  from member 177's (port 42) with the port changed. Appended to Blob 0 with the new table.

### 2. Blob 2 (`HD2_AppDSP1` model blob): parameter map

New nodes (12), all copies of existing node templates in the same map:

| New | Op | From |
|---|---|---|
| c4, c5, c6, c7 | `== 4/5/6/7` (op 67, like nodes 100/101/103) | input node 102 |
| o45 = c4 OR c5, o46 = c4 OR c6, o67 = c6 OR c7 | OR (op 88, like nodes 150/151) | |
| X36 = 150 OR o45, X39 = 151 OR o46, X1 = c1 OR c4, X48 = o45 OR o67 | OR | |
| W48: write root port 48 | op 1 (like node 106) | X48 |

Rewired: the writers of ports 36, 39, 42, 45 (nodes 106, 105, 104, 163) take X36, X39, X1, X1
instead of 150, 151, 100, 100. Constants 4..7 and W48's data go after the old tables.

Method: hxtra's, used on the unit for the HX Stomp's gain-reduction meter knobs
(`hxtra/tools/patch_comp.py` `blob_add_knobs`). New copies of the node, edge, input and slot tables
are appended to the map and the header points at them; the old copies stay as unused words. The
size words (header 12..17) are recomputed from the tables (`pmap_sizes`). The init records and the
relocation list (the blob's last table) are rebuilt after the map, in stock order. Plus one root
init record giving port 48 its default, 0 (off).

The test-2 renumbering of the headphone gains (paths 57/59, tree entries 41/42) stays.

### 3. Entry 4 (model database): `phonesSelect` range

The parameter record at Entry 4 `0x81bcc`: int max **3 -> 7**. The I/O store reads its limits from
here at boot, so the menu allows 1..7. The record's display labels (`1`..`3` metadata) are left
alone: the Floor's menu takes its text from the main program (below). If the menu turns out to
count those labels instead, values 4..7 would not be reachable (a harmless failure); then the
labels are added in a follow-up.

### 4. Entry 0 (main program, ARM): value names

- A new 8 x 20-byte name list (slot 0 unused, as stock) in the seg0 cave the NAM build already uses.
  It costs 160 of the ~3.6 KB left. Needs a small hook in `stage_main.py` so a feature can add
  data to the cave before it is spliced in. Without the flag, the build stays byte-identical.
- The formatter's literal for setting 158 (`0x28095260`, loaded only by `0x28094ff6`):
  `0x280999f4` -> the new list. One word. No ARM code changes; the formatter already indexes the
  list by value (`list + value * 20`).

No ARM code branches on the Headphones Monitor value (checked: the other uses of 158 are generic
save/restore loops over all I/O settings), and HX Edit shows no Floor globals.

## Offline checks (in the build)

- Stock-bytes checks for every word read or changed (hxtra practice).
- **Truth table:** a small evaluator for the four node kinds used (int input, `==`, OR, write) runs
  the new map for values 1..7. Every port must match the table above, and values 1..3 must give
  exactly the writes of the stock map.
- The map's size words agree with its tables; every node, edge and input row of the stock map is
  still present and unchanged except the four rewired edges.
- Blob 0: `sharc_blob0_check`; the decode checks of test 2; DSP1 DM/PM within the heaps (the new
  connection record costs no DSP memory).
- Entry 0: the literal and the list; the existing ARM guard and IR-title tests; KernelCheck.
- The default build is still `d44f6168…`.

## Risk

| | |
|---|---|
| ARM | one literal word and 160 bytes of data; no code |
| DSP | the parameter-map rebuild is the new part. hxtra's method has run on the Stomp, but not on the Floor and not with rewired edges. A malformed map most likely shows as Headphones Monitor not switching (wrong or no headphone feed), or DSP1 refusing the graph (silence or splash hang) |
| Recovery | footswitches 6 + 12 at power-on, Updater Offline Mode, stock 3.80.0 |

Overall: **medium**, one step up from test 2.

## On the unit

Headphone level at minimum. Then:

1. Boots; Headphones Monitor lists the 7 values with their names.
2. Values 1..3 behave as stock: no Return 3/4 in the headphones.
3. 4..6: the stock source plus Return 3/4; 7: Return 3/4 only.
4. Tuner on with 4..7: the return stays.
5. Power-cycle: the chosen value is kept.
6. USB playback, Master Volume, FX loops, DSP load as before.
7. Set back to 1..3 before installing anything else.

## Result on the unit (2026-11-16): PASS

- Boots normally; Headphones Monitor lists all 7 values with their names (the Entry 4 labels were
  not needed: the menu uses the max).
- Every value sounds as in the table above.
- Return 3/4 stays audible with the tuner on.
- The chosen value survives a power cycle.
- USB playback is heard on values 1..6 and not on 7 (Return 3/4 only), which is what the user wants.
- Multi is noticeably quieter than the other values. Expected: in stock, port 45 (the headphone
  gains) is on only for Multi, presumably a pad because Multi sums several outputs. Values 1..3 were
  checked offline to give exactly the stock writes, so this is stock behaviour, not a regression.
  Multi+Ret 3/4 has port 45 on as well.
