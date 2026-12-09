# Test build 14: Key Listen on Hard Gate Mono (headphones only), Key "DI" shown as "Guitar"

Status: **PASSED on the unit 2026-11-24.** Owner: "Everything works as planned on GK14." One difference from the
design: with more than one block on Key Listen On, only the **first** block is heard (the design expected the keys
to add). The owner is fine with that ("Blending many listening blocks would not make things better"); the cause is
not known yet. GK14 is the new reference build (recovery stays GK11, which has no Listen). Built 2026-11-24: `build_floor2.py <stock> --phones-menu --gate-key --bus-peek --key-filters
--key-listen --key-label --tag GK14` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY14_TEST_GK14.hxf`,
MD5 `07eae543db8e64d3cdf0b77df696358f` (log `build/build_gk14.log`). Code: `floor/stage_key_listen.py`, `floor/stage_key_label.py`.
Design and research: `KEY_LISTEN_PLAN.md`; the failed first try: [KEY_LISTEN_TEST13.md](KEY_LISTEN_TEST13.md).

**Test build only: don't save presets with Key Listen on.** In this build Listen can only change the
headphones, never a main output, but the save guard doesn't exist yet.

## What changed from build 11 (GK11)

The same feature as test 13, which failed at boot because DSP1's graph grew to 248 members.

Two features, each on its own flag:

**`--key-listen`**: a **Key Listen** knob (Off / On, slot 9, default Off) on Hard Gate Mono. On: the
headphones carry only what the gate's detector hears (its key after Low Cut / High Cut), and nothing else:
no outputs, no USB playback, no Return 3/4. Main outputs, sends and USB outs are untouched.

| Where | Change |
|---|---|
| DSP code (Entry 2) | two small primitives, ListenWrite / ListenRead (43 instructions), in the place of three stock primitives no graph uses (`0x20f`, `0x105`, `0x104`, ISA `0x8ea06..0x8ea66`; stock bytes checked, nothing branches there) |
| Hard Gate Mono | member 7 = ListenWrite: adds the key into stereo bus 11 (left) and a 1.0 "listening" flag (right), enabled by the knob (root port 1); output member 7 -> 8; cost 170 -> 180 |
| DSP0 system graph | member 85 reads stereo bus 11 instead of bus 1, so link channels 2/3 (received nowhere in stock) carry the listen feed to DSP1 |
| DSP1 system graph | members 199/200 (the phones menu's filler: duplicate receives of 26/27) receive links 2/3 into buffers 6/7 instead; member 238 (the read of the headphone bus) -> ListenRead: DSP0's feed (buffers 6/7) + bus 11; where the flag is set, both phone channels = the key. **No member added: DSP1 stays at 245** (memory unchanged) |

Path 2's gates run on DSP1 and write bus 11 there directly, so **path 2 works too**. Several listening
gates add up. Listen reaches DSP1 one 16-sample period later (0.33 ms).

**`--key-label`**: the Key knob's second value shows **"Guitar"** instead of "DI" (display only; presets
keep the value).

Checks that passed (stage and build): the simulator runs both primitives on the built DSP code (Listen off,
one / two DSP1 gates, DSP0's feed alone and with a DSP1 gate, flags on only some samples; both buses left zeroed; no writes elsewhere; dirty L
registers); Blob 0 changes only the listed members, heaps unchanged; the gate's model blob keeps the stock
rules and the Key / Key Listen maps evaluate; Entry 4 / 0 as listed; KernelCheck, l6ia_verify ALL OK,
phones-menu, bus-peek simulator, guard and IR-title tests.

## On the unit

Headphones on for all of it; a main output going to an amp or monitors for steps 3 and 4.

1. Boots, grey "GK14". Hard Gate Mono shows a **Key Listen** knob (Off), and Key reads **Self / Guitar**.
2. Key Listen Off everywhere: everything as GK11 (gate, Key, Low / High Cut, headphones with every
   Headphones Monitor value, USB playback in the phones, Return 3/4).
3. **Path 1**, a Hard Gate with Key = Guitar (guitar in **Guitar In**), Key Listen **On**: the phones carry
   only the dry guitar; Low Cut / High Cut audibly change it. The main output keeps the normal processed
   sound. USB playback and Return 3/4 are silent in the phones.
4. Key = Self with Listen On: the phones carry the gate's own input (what reaches the gate), filtered.
5. Listen Off again: the phones go back to normal. (A click when switching is expected in this build.)
6. **Path 2**: steps 3 to 5 with a gate on path 2.
7. Two gates with Listen On (one per path, or both on one path): you hear both keys added. **On the unit: only the first listening block is heard.** (Explained on GK15, 2026-11-24: the keys do add; two identical keys just sound like one.)
8. Tuner on while listening: do the phones keep the key? (Observation only.)
9. Load an older preset with a Hard Gate: Key Listen is Off. Save nothing with Listen on.

| Result | Means | Next |
|---|---|---|
| Boot hangs / DSP silent everywhere | a graph or the code was refused | GK11; split DSP code vs graph changes |
| Phones silent all the time, mains fine | ListenRead (member 238) is wrong | test with the DSP1 swap only |
| Boot failure again (-33) | not (only) the member count | bisect: DSP code + rows alone, then system graphs, then the gate |
| Path 2 listens, path 1 doesn't | the DSP0 -> DSP1 link part (85, 245..247) | check link 2/3 |
| Neither path listens, phones normal | the gate member, its enable or the knob map | split knob vs member |
| Everything works | Listen test 1 passed | path 2 already covered; next: the save guard |

Risk: **medium to high**: new DSP code in place of stock code, both system graphs change, and a new knob.
Main outputs are not touched by any change. Worst likely: no headphone sound, or a refused graph (silence
or a hang at the splash). Recovery: reinstall **GK11**, footswitches 6 + 12 at power-on if needed.
Before installing other firmware: Headphones Monitor back to 1..3.
