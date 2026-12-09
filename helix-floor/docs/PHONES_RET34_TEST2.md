# Test build 2 plan: Return 3/4 always in the headphones, without taking anything away

## Result on the unit (2026-11-16): PASS

Boots normally. Return 3 -> left, Return 4 -> right in the headphones; no path 2 leak; USB
playback works; the return stays audible with the tuner on; Master Volume works; FX Loop blocks
on Return 3/4 work; DSP load looks normal. Next: the menu build (new Headphones Monitor values).

Status: **built 2026-11-16, flashed 2026-11-16.** `build_floor2.py <stock> --phones-ret34-test` ->
`helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESRET34_TEST2.hxf` (MD5 `62246620fac42676659e8dca00fa9926`).
All build checks pass; the packed file decodes as below; DSP1 graph DM/PM 19,179 / 8,638 within
heaps 19,213 / 8,638; the default build is still `d44f6168…`. (Implementation note: the "path pool"
in blob 2 also holds parameter values as 1-word records; only paths 57/59 name a moved member.)

Replaces the first test build ([PHONES_RET34_TEST.md](PHONES_RET34_TEST.md)),
which proved the idea (Return 3 left, Return 4 right, audible with the tuner on) but overwrote the
USB In 1/2 playback members. Background in [HEADPHONES.md](HEADPHONES.md).

Same goal and same feature: no menu, no ARM change. Return 3/4 is added to the headphone bus all
the time. A test build, followed by the menu build.

## Idea: free five slots by moving the headphone group to the end

DSP1's system graph `0x600001` runs its members in order. The headphone output group is the
last thing that needs bus 10:

| Stock | Member |
|---|---|
| 197 | read bus 10 -> b4/b5 |
| 198, 199 | `headphoneFollowsMaster` / Master Volume gains |
| 200, 201 | Headphone_Out L / R |

Nothing after 201 writes bus 10 or reads what 197..201 produce, so the group can run at the very
end of the list instead (same pass, no added latency). That frees positions 197..201 for the new
members, **right after the last bus-10 write (192)**, and no other member changes number.

New member table (243 members; stock 238):

| Position | Member | Notes |
|---|---|---|
| 0..196 | stock 0..196 | unchanged, same numbers |
| 197 | receive ch 26 (Return 3) -> b4 | filler: the same receive as 199, harmless |
| 198 | receive ch 27 (Return 4) -> b5 | filler: the same as 200 |
| 199 | receive ch 26 -> b4 | |
| 200 | receive ch 27 -> b5 | |
| 201 | write b4/b5 -> bus 10, no enable binding | |
| 202..237 | stock 202..237 | unchanged, same numbers |
| 238..242 | stock 197..201 (the headphone group) | moved; own-index words updated |

(Five slots must be filled to keep 202..237 in place; two duplicate receives are the simplest
harmless fillers. b4/b5 are dead between 192 and 202.)

## What has to be renumbered

Only the moved members that something refers to: **198 -> 239 and 199 -> 240** (the
headphone gains). Searched the whole model blob (blob 2) for them; the only references are:

| Where | Word | Stock | New |
|---|---|---|---|
| Path pool, path 57 (used by `headphoneFollowsMaster`/`masterVolume` writes and the -12 dB init) | blob2[58] | 199 | 240 |
| Path pool, path 59 (the same for the other gain) | blob2[60] | 200 | 241 |
| Node tree, root child 42 (member 198) | blob2[3026] | 199 | 240 |
| Node tree, root child 41 (member 199) | blob2[3022] | 200 | 241 |

(1-based member numbers, as the blob stores them.) Every other match of those values is an
offset or a count, checked by context. 197, 200, 201 are referenced nowhere. The ARM side
addresses members by node-tree index (41/42 stay the same), so it sees no change.

The stage will not rely on that search alone: it parses the path pool and the root's node-tree
children, and asserts that exactly these four words name a moved member before changing them.

## Blob 0 changes

- The new 243-record table is appended to Blob 0 (4,860 words; room left in the reserved buffer:
  93,042), and `0x600001`'s header gets the new count and offset. Nothing that is already in Blob 0
  moves: the old table stays as unused words, and the NAM kernel's tables keep their places.
- New records point only at existing lists (from stock members 58, 59 and 177), as in test 1.
- Moved records keep their connection records (198/199 stay bound to root port 45).

## Memory budget

The build sizes heap A (DM) and heap B (PM) to the larger of the two system graphs:

| | DSP0 graph | DSP1 graph now | DSP1 after | Heap |
|---|---|---|---|---|
| DM | 19,213 | 19,174 | **19,179** (+5) | 19,213 |
| PM | 8,589 | 8,638 | 8,638 (+0) | 8,638 |

The new members fit DSP1's spare DM (39 words), and they need no PM. The stage asserts both, so
a later change that eats the margin fails the build instead of the boot.

## Code

- `stage_phones_ret34b.py` (replaces the test-1 stage in the build):
  1. Stock-bytes check of the records and list words it copies or moves, the four reference
     words, and `0x600001`'s header (238 members at `0x1fed`).
  2. Build the new table; append it to Blob 0 (the stage_kernel helper); update the header.
  3. Locate blob 2 through Entry 5's directory (it moves when Blob 0 grows); change the four words.
  4. Check: `sharc_blob0_check`; decode the new graph (positions 197..201 as above, 238..242 equal
     stock 197..201 apart from the index words, 0..196 and 202..237 byte-identical); every path and
     root tree slot now resolves to the same member *type* it did before; DM/PM sums within the heaps.
- `build_floor2.py --phones-ret34-test` switches to the new stage; the old stage stays in the repo
  for the record but is no longer used.
- `test_phones_ret34b.py` against the stock file, plus a check that the default build is still
  `d44f6168…`.

## Risk

| | |
|---|---|
| ARM code | none changed |
| What can go wrong | the headphone group misbehaving after the move (no headphones, or no Master Volume/`headphoneFollowsMaster` effect on them) if a reference was missed; DSP1 refusing the graph (silence or splash hang) |
| Less likely than test 1 | nothing is overwritten; USB playback, outputs and meters keep their members |
| Recovery | footswitches 6 + 12 at power-on, Line 6 Updater Offline Mode, stock 3.80.0 |

Overall: **low-to-medium**, the same class as test 1 (a system-graph change), with more moving
parts (a relocated table, four renumbered words) but nothing taken away.

## On the unit

Headphone level at minimum first. Then:

1. Boots; presets load; guitar normal on the main outs.
2. Return 3 -> left, Return 4 -> right in the headphones, on Multi / 1/4" / XLR.
3. **No path 2 on the right**, on any setting (the test-1 defect).
4. **USB playback** (USB In 1/2) heard as before, both sides.
5. Tuner on: the return stays.
6. Master Volume and `headphoneFollowsMaster` behave as on stock (check Volume Knob Controls is
   not on Digital first).
7. FX Loop blocks on 3/4 work; DSP load as on the NAM build.
