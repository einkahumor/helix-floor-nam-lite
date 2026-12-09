# How the DSP sets up a block's parameter map (found 2026-11-23)

The cause of the Hard Gate key-filter failures (builds 7, 8, 9; tests 10C..10F). Read from Entry 2's VISA
code (`tools/sharc/visa_dis.py`), function at short-word **0x17a95b** (internal memory). It is recursive.

Inputs: I5 = the map (a model blob's parameter map, refs already relocated), I4 -> a word budget, R4 = the
map's own base (map-relative offsets), R14 = the blob's base (blob offsets). It takes from the budget, in order:

| Taken | Then relocates (if not 0) | Walks |
|---|---|---|
| 24 (the header) | | |
| 10 x word 18 (nodes) | word 0 (+R4) | each node: takes node word 7; node word 0 (its data) +R14 |
| 6 x word 19 | word 2 (+R4) | each 6-word item: takes item word 4; item word 0 +R14 |
| 4 x word 20 (edges) | word 4 (+R4) | |
| 4 x word 21 (D) | word 6 (+R4) | |
| 4 x word 22 (E) | word 8 (+R4) | |
| 8 x word 23 | word 10 (+R4) | **each 8-word entry: word 0 +R14, and if it was not 0, recurse into it as a nested map** |

Fails (returns < 0, the block's map never runs) when the budget runs out.

So **word 10 points at the member table: word 23 entries of 8 words**, one per sub-list member. Stock (all
862 blobs): it sits right after the E table (`pm[10] == pm[8] + 4 * pm[22]`), all zeros except in 84 system
blobs whose entries are real nested maps. (Earlier notes called words 2 and 10 "untrusted end markers":
they are the word-19 item table and this member table.)

The gate: build 3 rebuilt the map's tables at its end but left word 10 at 241, a table with room for 2
entries, and put the Key writer's data at 257. Build 9 set word 23 = 4: entries 3 and 4 covered 257..272,
the Key writer's data and the start of the nodes, so the setup took a path ref for a nested map and failed.
With word 23 = 2 and 4 sub-list entries (builds 7, 8, test 10D), the members past the table broke it too.
10A/10B kept 2 entries and passed.

Rules, now in `model_blob.stock_rules` (checked every build):
- word 23 == the sub-list count (786 single-path blobs);
- the word-10 table (8 x word 23) lies inside the map and overlaps no node, table or node data.

`stage_gate_keyfilt.member_table()` gives the gate a fresh zero table at the map's end (build 11). Any
future change that adds members to a block's tree/sub list (other dynamics blocks, Key Listen) needs the same.
