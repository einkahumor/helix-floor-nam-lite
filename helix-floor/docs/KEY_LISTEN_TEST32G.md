# Test builds 32G / 32H: the phones' read (238), memory vs. code

Status: **32G FAILED (does not boot), 32H boots (owner, 2026-12-03).** So the boot failure is the **2nd DM word**
at a read (238), not the code. 32H: everything works (Headphones Monitor, 1/4", XLR, the warning, exclusive Listen,
Clear Listen) **except Listen itself: the phones don't change with Listen On** (Key Self or Guitar). Owner
re-checked GK31 (2026-12-03): **Listen works there**, so 32H's silence is ListenOut's fault. Likely cause (offline): GK32F's shortened ListenOut relied on M6 / M14 = 1 (C-runtime
constants), but stock DSP primitives set M6 (21 places) and M14 (5), so at 238 they hold whatever the last block left:
DSP0's key / flags go to the wrong words of bus 11 and the flag never reaches 0.5. (The simulator had preset them to 1;
it now starts with every M register dirty.) Next: GK32I ([KEY_LISTEN_TEST32I.md](KEY_LISTEN_TEST32I.md)). GK32F ([KEY_LISTEN_TEST32F.md](KEY_LISTEN_TEST32F.md)) kept 0x104's code
stock and still failed with "-33" (owner, 2026-12-03), so 0x104 was not the cause. Every failing build (32C, 32D, 32E,
32F) changed DSP1 member 238 (the phones' read) in two ways, and the booting ones (32A, 32B) didn't:
- **memory**: 2 DM words instead of 1 (Blob 0 member 238 and registry row 0x105);
- **code**: 238 runs ListenOut instead of GK31's ListenRead.

"-33" is the error GK13 showed when DSP1's graph went over its member cap: a DSP-side start failure. (The scribble
strip text seen in the photos comes from entering update mode, not from the failure.)

Each build is GK31 plus one of the two (command as GK32 with `--route-part=dmonly` / `codeonly`):

| Build | Holds | File (`build/`) | MD5 | Log |
|---|---|---|---|---|
| GK32G | memory only: row 0x105 and member 238 at 2 DM words; GK31's ListenRead code | `Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY32G_TEST_GK32G.hxf` | `90c8a3efa04f5c48c8ad06084999c471` | `build_gk32g.log` |
| GK32H | code only: GK32F's ListenOut at `0x8ea16` (where ListenRead was), stock init / control, 1 DM word; Blob 0 as GK31 | `..._GATEKEY32H_TEST_GK32H.hxf` | `ca0555192e84436e52f58230e4395fd1` | `build_gk32h.log` |

Offline diff against GK31: **32G** Entry 2 DM `0x20059e` (row 0x105's DM field, 1 -> 2) and Blob 0 member 238
field 13 (1 -> 2) only; **32H** Entry 2 PM `0x8ea16..0x8ea4b` only (row 0x105 byte for byte GK31's, since ListenOut
starts where ListenRead did); both: Entry 0 only the tag text and its CRC, 0x104's code stock. Every build check
passes (KernelCheck, relocation, `ALL OK`, every guard test). No hook R, no new parameter in either.

In 32H only the phones run ListenOut (bus 10 path: replace where a block is listening, then bus 11 = DSP0's feed
for the next block). Its control / init are the stock read's, so state word 1 is never written; the phones path
never reads it.

## On the unit

Each from GK31 (or straight from one to the other):
1. Boots to the grey "GK32G" / "GK32H" tag? A preset plays on phones, 1/4" and XLR?
2. If it boots: Listen On on a Hard Gate (on each path): the phones get the key, 1/4" / XLR normal (as GK31).

| 32G | 32H | Means | Next |
|---|---|---|---|
| fails | boots | 2 DM words at 238 (memory) | find why DSP1 can't take 1 more word (heap / allocation), or keep 1 word and hold the Listen Output value elsewhere |
| boots | fails | ListenOut's phones path | compare with ListenRead line by line; split the code further |
| fails | fails | both, or the change to row 0x105 itself | single-field builds |
| boots | boots | only the two together (or the four outputs) | pair test |

Risk: by design one of them likely won't boot. Recovery: **GK31** (footswitches 6 + 12 at power-on if it won't boot,
then the Line 6 Updater). Before installing other firmware: Headphones Monitor back to 1..3.
