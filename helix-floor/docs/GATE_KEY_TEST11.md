# Test build 11: Low Cut / High Cut on Hard Gate Mono, with the member table fixed

Status: **PASSED on the unit 2026-11-24.** User: audio passes, knobs and gain-reduction meter work, Key Self
and Key DI both work (DI retested with the guitar in Guitar In), and Low Cut / High Cut seem to work on both.
Mic also checked on GK11 (2026-11-24): Mic on path 1 and path 2, Multi (Mic + guitar), and a Key DI gate on path 2
opens on the guitar, not the Mic. So build 2's Mic reroute (link channel 28) is confirmed.
This is the new reference build (recovery: GK11, then GK6).
So the member-table fix is right. Offline: Blob 0 and the DSP code are identical to 10B apart from the
filters' init lists; Entries 0 and 4 and blob 11 carry the knobs. (An earlier "DI silent" result was void:
the guitar was in Aux, and the DI key reads Guitar In.)

Was: built 2026-11-23. `build_floor2.py <stock> --phones-menu --gate-key --bus-peek
--key-filters --tag GK11` -> `helix-floor/build/Helix_Floor_v3.80.0_NAM2_PHONESMENU_GATEKEY11_TEST_GK11.hxf`,
MD5 `82cd19a17685560bfc9813c9f215cb09` (log `build/build_gk11.log`). Code: `stage_gate_keyfilt.py`.
All build checks pass, plus KernelCheck, l6ia_verify ALL OK, guard and IR-title tests, bus-peek simulator,
and the new stock rule on map word 10.

## What changed from build 9

Only the gate map's member table (docs/MAP_SETUP.md): word 10 241 -> 790, a fresh table of 4 x 8 zero words at
the map's end (map 790 -> 822 words). Decoded: everything else in Entries 0, 4, 5 is build 9's (plus the tag).

Build 9's feature, unchanged: two stock biquads (12 dB/oct) filter the gate's key after the DI Peek; knobs
"Low Cut" (slot 7, default 19.9 Hz = Off) and "High Cut" (slot 8, default 20.1 kHz = Off), the EQ block's
ranges; gate cost 115 -> 170.

## On the unit

1. Boots, grey "GK11". Hard Gate Mono has two more knobs, Low Cut and High Cut.
2. Stock knobs work again: Level, Open/Close/Hold/Decay, Key Self vs DI, gain reduction meter.
3. Low Cut up (e.g. 500 Hz+): the gate reacts less to low notes / palm mutes. High Cut down (e.g. 1 kHz):
   less to pick attack. Both at Off: as build 6.
4. Existing presets with the Hard Gate load (the rebuild handles the two new parameters).

Risk: medium (new knobs = model database and main program changes, as build 9, which booted). Recovery:
reinstall build 6; footswitches 6 + 12 at power-on. Before installing other firmware: Headphones Monitor
back to 1..3.
