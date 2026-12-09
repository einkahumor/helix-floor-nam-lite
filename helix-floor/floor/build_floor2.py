#!/usr/bin/env python3
"""Personal build, 2 NAM blocks per DSP: Helix Floor 3.80.0 with NAM A2 Lite on test2c's layout
(DESIGN_2NAM.md). PC only, never shared.

Stages (as build_floor.py, with):
  1. stage_slots2  Entry 5: each DSP's 3rd big slot -> normal size; Entry 2: heaps a, b shrunk to match
  2. stage_model   NAM_KERNEL=nam_floor4: the instance sizes and SDRAM (0x5800) of the 2-slot kernel
  3. stage_kernel  NAM_KERNEL=nam_floor4: weights streamed on EP DMA channel 1 (KernelCheck first)
  4. stage_main    NAM_MAX_BLOCKS=16: no block cap (all 16 slots stay), max 2 big-slot blocks per DSP

usage: build_floor2.py <stock Helix_Floor_v3.80.0_0x7d01f5efb.hxf> [-o out.hxf]
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upstream import TOOLS  # noqa: E402
import build_floor as bf  # noqa: E402

ROOT = bf.ROOT


def main():
    argv = sys.argv[1:]
    if not argv:
        sys.exit(__doc__)
    stock = os.path.abspath(argv[0])
    assert hashlib.md5(open(stock, "rb").read()).hexdigest() == bf.STOCK_MD5, "not the stock Floor 3.80.0 file"
    out = os.path.abspath(argv[argv.index("-o") + 1]) if "-o" in argv else \
        os.path.join(ROOT, "build", "Helix_Floor_v3.80.0_NAM2_PERSONAL.hxf")
    b = os.path.join(ROOT, "build")
    if "--e555" in argv:                     # EXPERIMENT: ID 555 hybrid; everything stays in build/EXPERIMENT-555
        os.environ["NAM_555"] = "1"
        b = os.path.join(ROOT, "build", "EXPERIMENT-555")
        v = next((a.split("=", 1)[1] for a in argv if a.startswith("--variant=")), "hybrid")   # stage_main.V555
        os.environ["NAM_555_VARIANT"] = v
        if "-o" not in argv:
            out = os.path.join(b, "Helix_Floor_v3.80.0_NAM555_EXP.hxf" if v == "hybrid" else
                               f"Helix_Floor_v3.80.0_NAM555_{v.upper()}_EXP.hxf")
        assert os.path.dirname(out) == b, "an --e555 build must write into build/EXPERIMENT-555"
    os.makedirs(b, exist_ok=True)
    s0, s1, s2, s3, s4 = (os.path.join(b, f"floor2_{n}.l6ia") for n in ("stock", "s1", "s2", "s3", "s4"))
    bf.run(os.path.join(TOOLS, "hxf.py"), "unpack", stock, s0)
    diag = "--diag" in argv                  # the beep-code test image (nam_floor5d)
    meter = "--meter" in argv                # the cycles meter test image (nam_floor5m)
    probe = "--probe" in argv                # the tap-list DMA probe image (nam_floor5t)
    profile = "--profile" in argv            # the where-does-the-time-go image (nam_floor5p)
    profile2 = "--profile2" in argv          # the compute split by section (nam_floor5q)
    ch1 = "--ch1" in argv                    # weights on EP DMA channel 1 (exp_ch1_nomask: nam_floor4, no LRPTL)
    if diag or meter or probe or profile or profile2:
        os.environ["NAM_DIAG"] = "1"         # (no KernelCheck: the output is a code / the meter)
        out = out.replace("NAM2_PERSONAL", "NAM2_DIAG" if diag else "NAM2_PROBE" if probe else "NAM2_PROFILE" if profile else "NAM2_PROFILE2" if profile2 else "NAM2_METER")
        out = out.replace("NAM2_CH1", "NAM2_CH1_METER") if meter and "METER" not in out else out
    os.environ["NAM_KERNEL"], os.environ["NAM_MAX_BLOCKS"] = \
        ("nam_floor5d" if diag else "nam_floor5t" if probe else "nam_floor5p" if profile else "nam_floor5q" if profile2 else "exp_ch1_meter" if (meter and ch1) else "nam_floor5m" if meter
         else "exp_ch1_nomask" if ch1 else "nam_floor5"), "16"
    os.environ["NAM_MAX_STEADY"] = "60000"           # (bit-exact still checked; speed judged on the unit)
    menu = "--phones-menu" in argv            # Headphones Monitor + Return 3/4 options (docs/PHONES_MENU_PLAN.md)
    assert not (menu and "--phones-ret34-test" in argv), "--phones-menu already contains the Return 3/4 test"
    if menu:
        os.environ["PHONES_MENU"] = "1"           # stage_main: the value names
    if "--save-guard" in argv:                # TEST 15: Key Listen save guard, ARM (docs/KEY_LISTEN_TEST15.md)
        assert "--key-listen" in argv, "--save-guard guards --key-listen"
        os.environ["SAVE_GUARD"] = "1"            # stage_main: the two hooks (save_guard_arm.py)
    if "--load-guard" in argv:                # TEST 16: Key Listen load guard, ARM (docs/KEY_LISTEN_TEST16.md)
        assert "--save-guard" in argv, "--load-guard builds on --save-guard"
        os.environ["LOAD_GUARD"] = "1"            # stage_main: the body-unpack hook (load_guard_arm.py)
    if "--load-mark" in argv:                 # TEST 17: load guard marker, Key -> DI on load (docs/KEY_LISTEN_TEST17.md)
        assert "--load-guard" in argv, "--load-mark marks --load-guard's hook"
        os.environ["LOAD_MARK"] = "1"             # stage_main: load_guard_arm.apply(mark=True)
    if "--hook-probe" in argv:                     # TEST 18: hook probes in the Global Settings tag (docs/KEY_LISTEN_TEST18.md)
        assert "--load-guard" in argv and "--load-mark" not in argv, "--hook-probe: on --load-guard, without --load-mark"
        assert "--tag" in argv and argv[argv.index("--tag") + 1] == "GK18.....", '--hook-probe needs --tag "GK18....."'
        os.environ["HOOK_PROBE"] = "1"                 # stage_main: save_guard_arm / load_guard_arm with probe=True
    if "--save-mark" in argv:                 # TEST 19: save marker, hook A sets Key -> DI on save (docs/KEY_LISTEN_TEST19.md)
        assert "--load-guard" in argv, "--save-mark: on --load-guard (GK16's hooks)"
        assert "--load-mark" not in argv and "--hook-probe" not in argv, "--save-mark: one marker per build"
        os.environ["SAVE_MARK"] = "1"             # stage_main: save_guard_arm.apply(mark=True)
    if "--flow-guard" in argv:                # TEST 20: Key Listen flow guard, hook D on the raw preset images (docs/KEY_LISTEN_TEST20.md)
        assert "--load-guard" in argv, "--flow-guard builds on --load-guard (GK16's hooks)"
        assert not {"--load-mark", "--hook-probe", "--save-mark"} & set(argv), "--flow-guard: no diagnostic markers"
        os.environ["FLOW_GUARD"] = "1"            # stage_main: the whole-flow fill hook (flow_guard_arm.py)
    if "--flow-load" in argv:                 # TEST 21: Key Listen load guard, hook E on the stored preset images (docs/KEY_LISTEN_TEST21.md)
        assert "--flow-guard" in argv, "--flow-load builds on --flow-guard (GK20)"
        os.environ["FLOW_LOAD"] = "1"             # stage_main: flow_guard_arm.apply(load=True)
    if "--clip-guard" in argv:                # TEST 22: Key Listen clipboard guard, hook F on block copy (docs/KEY_LISTEN_TEST22.md)
        assert "--flow-load" in argv, "--clip-guard builds on --flow-load (GK21)"
        os.environ["CLIP_GUARD"] = "1"            # stage_main: clip_guard_arm.apply
    if "--excl-listen" in argv:               # TEST 23: exclusive Key Listen, hook G wraps the set call (docs/KEY_LISTEN_TEST23.md)
        assert "--clip-guard" in argv, "--excl-listen builds on --clip-guard (GK22)"
        os.environ["EXCL_GUARD"] = "1"            # stage_main: excl_guard_arm.apply
    if "--excl-notify" in argv:               # TEST 24: exclusive Key Listen, hook H wraps the change notify (docs/KEY_LISTEN_TEST24.md)
        assert "--clip-guard" in argv, "--excl-notify builds on --clip-guard (GK22)"
        assert "--excl-listen" not in argv, "--excl-notify replaces --excl-listen (hook G, GK23 failed)"
        os.environ["NOTIFY_GUARD"] = "1"          # stage_main: notify_guard_arm.apply
    if "--listen-table" in argv:              # TEST 25: one Listen-model table for every guard (docs/KEY_LISTEN_TEST25.md)
        assert "--excl-notify" in argv, "--listen-table builds on --excl-notify (GK24)"
        os.environ["LISTEN_TABLE"] = "1"          # stage_main: listen_table_arm.apply; hooks A..F, H call it
    if "--assign-guard" in argv:              # TEST 26: Key Listen assignments guard, hook S on the public set call (docs/KEY_LISTEN_TEST26.md)
        assert "--listen-table" in argv, "--assign-guard builds on --listen-table (GK25)"
        os.environ["ASSIGN_GUARD"] = "1"          # stage_main: assign_guard_arm.apply
    if "--clear-listen" in argv:              # TEST 27 / 28: Clear Listen in the Action menu, hooks I + J (docs/KEY_LISTEN_TEST27.md; fix: TEST28)
        assert "--assign-guard" in argv, "--clear-listen builds on --assign-guard (GK26)"
        os.environ["CLEAR_LISTEN"] = "1"          # stage_main: clear_listen_arm.apply
    if "--listen-all-panels" in argv:         # TEST 29: Clear Listen on every Action panel (empty, I/O, split / merge) (docs/KEY_LISTEN_TEST29.md)
        assert "--clear-listen" in argv, "--listen-all-panels builds on --clear-listen (GK28)"
        os.environ["CLEAR_ALL_PANELS"] = "1"      # stage_main: clear_listen_arm.apply_all_panels
    if "--listen-warn" in argv:               # TEST 30: recurring "Key Listen On" message while any Listen is On, hook K (docs/KEY_LISTEN_TEST30.md)
        assert "--listen-all-panels" in argv, "--listen-warn builds on --listen-all-panels (GK29)"
        os.environ["LISTEN_WARN"] = "1"           # stage_main: listen_warn_arm.apply
    if "--listen-out" in argv:                # TEST 31: Global Setting "Key Listen Output" (ID 74), setting only (docs/KEY_LISTEN_TEST31.md)
        assert "--listen-warn" in argv, "--listen-out builds on --listen-warn (GK30)"
        os.environ["LISTEN_OUT"] = "1"            # stage_main: listen_out_arm.apply
    if "--listen-route" in argv:              # TEST 32: Key Listen Output routing: Listen also on 1/4" / XLR / Digital (docs/KEY_LISTEN_TEST32.md; since GK32F ListenOut leaves 0x104 stock, docs/KEY_LISTEN_TEST32F.md)
        assert "--listen-out" in argv and "--key-label" in argv, "--listen-route builds on --listen-out (GK31)"
        route_part = next((a.split("=", 1)[1] for a in argv if a.startswith("--route-part=")), "all")
        # TEST 32A / 32B / 32C (GK32 bisect, docs/KEY_LISTEN_TEST32A.md): arm = hook R only; db = the model database
        # only (Entry 4 parameter + blob 2 map); dsp = the DSP code + Blob 0 only (ListenOut at the five reads)
        # TEST 32D / 32E (bisect of 32C, docs/KEY_LISTEN_TEST32D.md): dsp238 = 32C's Entry 2, only 238's DM words;
        # dspout = 32C with row 0x105's init / control back to the stock read's
        # TEST 32G / 32H (bisect of 32F, docs/KEY_LISTEN_TEST32G.md): dmonly = GK31 + 238 / row 0x105 at 2 DM words;
        # codeonly = GK31 + ListenOut's code at 238 (stock init / control, 1 DM word)
        # GK32I (docs/KEY_LISTEN_TEST32I.md): the full build, redesigned (1 DM word, Listen Output in one word); the
        # 32D..32H parts are no longer built (stage_listen_route_gk32h.py keeps them)
        # TEST 32J (docs/KEY_LISTEN_TEST32J.md): nohookr = GK32I without hook R (GK32I froze in the preset rebuild)
        # TEST 32K (docs/KEY_LISTEN_TEST32K.md): storew = GK32I with hook R replaced by hook W on the settings store
        # write (listen_store_arm.py): sent when ID 74 is written, never from the tick
        # TEST 32L (docs/KEY_LISTEN_TEST32L.md): bootw = GK32K plus hook B on the boot settings init 0x28151320 (sends
        # ID 74 once at boot; GK32K reset to Phones after a power-cycle)
        assert route_part in ("all", "arm", "db", "dsp", "nohookr", "storew", "bootw"), route_part
        if route_part in ("all", "arm"):
            os.environ["LISTEN_ROUTE"] = "1"      # stage_main: listen_route_arm.apply (hook R); stage_listen_route.py below
        if route_part in ("storew", "bootw"):
            os.environ["LISTEN_STORE"] = "1"      # stage_main: listen_store_arm.apply (hook W); stage_listen_route.py below
        if route_part == "bootw":
            os.environ["LISTEN_BOOT"] = "1"       # stage_main: + hook B (listen_store_arm.apply boot=True)
    if "--listen-plus" in argv:               # TEST 33: Key Listen Output names "Phones + 1/4\"" etc. (the key stays on the phones too; docs/KEY_LISTEN_TEST33.md)
        assert "--listen-route" in argv and "--route-part=bootw" in argv, "--listen-plus builds on GK32L (--route-part=bootw)"
        os.environ["LISTEN_PLUS"] = "1"           # stage_main: listen_out_arm names (configure(plus=True))
    bf.run(os.path.join(HERE, "stage_slots2.py"), s0, s1)
    bf.run(os.path.join(HERE, "stage_model.py"), s1, s2)
    bf.run(os.path.join(HERE, "stage_kernel.py"), s2, s3)
    bf.run(os.path.join(HERE, "stage_main.py"), s3, s4)
    del os.environ["NAM_KERNEL"], os.environ["NAM_MAX_BLOCKS"]
    os.environ.pop("NAM_DIAG", None)
    os.environ.pop("PHONES_MENU", None)
    os.environ.pop("SAVE_GUARD", None)
    os.environ.pop("LOAD_GUARD", None)
    os.environ.pop("LOAD_MARK", None)
    os.environ.pop("HOOK_PROBE", None)
    os.environ.pop("SAVE_MARK", None)
    os.environ.pop("FLOW_GUARD", None)
    os.environ.pop("FLOW_LOAD", None)
    os.environ.pop("CLIP_GUARD", None)
    os.environ.pop("EXCL_GUARD", None)
    os.environ.pop("NOTIFY_GUARD", None)
    os.environ.pop("LISTEN_TABLE", None)
    os.environ.pop("ASSIGN_GUARD", None)
    os.environ.pop("CLEAR_LISTEN", None)
    os.environ.pop("CLEAR_ALL_PANELS", None)
    os.environ.pop("LISTEN_WARN", None)
    os.environ.pop("LISTEN_OUT", None)
    os.environ.pop("LISTEN_ROUTE", None)
    os.environ.pop("LISTEN_STORE", None)
    os.environ.pop("LISTEN_BOOT", None)
    os.environ.pop("LISTEN_PLUS", None)
    if menu:
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "test_phones_menu.py"), stock)
        bf.run(os.path.join(HERE, "stage_phones_menu.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("NAM2_PERSONAL", "NAM2_PHONESMENU")
    if "--phones-ret34-test" in argv:        # TEST 2: Return 3/4 always in the headphones (docs/PHONES_RET34_TEST2.md)
        s5 = os.path.join(b, "floor2_s5.l6ia")   # (test 1, stage_phones_ret34.py, overwrote USB In 1/2: not used)
        bf.run(os.path.join(HERE, "test_phones_ret34b.py"), stock)
        bf.run(os.path.join(HERE, "stage_phones_ret34b.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("NAM2_PERSONAL", "NAM2_PHONESRET34_TEST")
    if "--gate-key" in argv:                  # TEST 3: Hard Gate Mono Key Self / DI, both paths (docs/GATE_KEY_TEST2.md, build 3)
        assert menu and "--gate-key-test" not in argv, "--gate-key builds on --phones-menu and replaces --gate-key-test"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_key2.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace(".hxf", "_GATEKEY3_TEST.hxf")
    if "--bus-peek" in argv:                  # TEST 6: Peek / Overwrite bus primitives, any number of DI gates (docs/GATE_KEY_TEST6.md)
        assert "--gate-key" in argv and "--gate-key-multi" not in argv, "--bus-peek builds on --gate-key"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_bus_peek.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY3_TEST.hxf", "_GATEKEY6_TEST.hxf")
    if "--key-filters" in argv:               # TEST 11 (7..10F failed): Low Cut / High Cut on Hard Gate Mono (docs/GATE_KEY_TEST11.md)
        assert "--bus-peek" in argv, "--key-filters builds on --bus-peek"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_keyfilt.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY6_TEST.hxf", "_GATEKEY11_TEST.hxf")
    if "--key-listen" in argv:                # TEST 14: Key Listen on Hard Gate Mono, headphones only (docs/KEY_LISTEN_TEST14.md;
                                              # test 13 appended 3 DSP1 members and failed at boot)
        assert "--key-filters" in argv, "--key-listen builds on --key-filters"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_key_listen.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY11_TEST.hxf", "_GATEKEY14_TEST.hxf")
            if "--save-guard" in argv:
                out = out.replace("_GATEKEY14_TEST.hxf", "_GATEKEY15_TEST.hxf")
            if "--load-guard" in argv:
                out = out.replace("_GATEKEY15_TEST.hxf", "_GATEKEY16_TEST.hxf")
            if "--load-mark" in argv:
                out = out.replace("_GATEKEY16_TEST.hxf", "_GATEKEY17_TEST.hxf")
            if "--hook-probe" in argv:
                out = out.replace("_GATEKEY16_TEST.hxf", "_GATEKEY18_TEST.hxf")
            if "--save-mark" in argv:
                out = out.replace("_GATEKEY16_TEST.hxf", "_GATEKEY19_TEST.hxf")
            if "--flow-guard" in argv:
                out = out.replace("_GATEKEY16_TEST.hxf", "_GATEKEY20_TEST.hxf")
                if "--flow-load" in argv:
                    out = out.replace("_GATEKEY20_TEST.hxf", "_GATEKEY21_TEST.hxf")
                if "--clip-guard" in argv:
                    out = out.replace("_GATEKEY21_TEST.hxf", "_GATEKEY22_TEST.hxf")
                if "--excl-listen" in argv:
                    out = out.replace("_GATEKEY22_TEST.hxf", "_GATEKEY23_TEST.hxf")
                if "--excl-notify" in argv:
                    out = out.replace("_GATEKEY22_TEST.hxf", "_GATEKEY24_TEST.hxf")
                if "--listen-table" in argv:
                    out = out.replace("_GATEKEY24_TEST.hxf", "_GATEKEY25_TEST.hxf")
                if "--assign-guard" in argv:
                    out = out.replace("_GATEKEY25_TEST.hxf", "_GATEKEY26_TEST.hxf")
                if "--clear-listen" in argv:
                    out = out.replace("_GATEKEY26_TEST.hxf", "_GATEKEY27_TEST.hxf")
                if "--listen-all-panels" in argv:
                    out = out.replace("_GATEKEY27_TEST.hxf", "_GATEKEY29_TEST.hxf")
                if "--listen-warn" in argv:
                    out = out.replace("_GATEKEY29_TEST.hxf", "_GATEKEY30_TEST.hxf")
                if "--listen-out" in argv:
                    out = out.replace("_GATEKEY30_TEST.hxf", "_GATEKEY31_TEST.hxf")
                if "--listen-route" in argv:
                    rp = next((a.split("=", 1)[1] for a in argv if a.startswith("--route-part=")), "all")
                    sfx = {"all": "32", "arm": "32A", "db": "32B", "dsp": "32C", "dsp238": "32D", "dspout": "32E",
                           "dmonly": "32G", "codeonly": "32H", "nohookr": "32J", "storew": "32K", "bootw": "32L"}[rp]
                    out = out.replace("_GATEKEY31_TEST.hxf", f"_GATEKEY{sfx}_TEST.hxf")
                if "--listen-plus" in argv:
                    out = out.replace("_GATEKEY32L_TEST.hxf", "_GATEKEY33_TEST.hxf")
    if "--key-label" in argv:                 # rides along with TEST 14: Key value "DI" shown as "Guitar" (docs/KEY_LISTEN_TEST14.md)
        assert "--gate-key" in argv, "--key-label builds on --gate-key"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_key_label.py"), s4, s5)
        os.replace(s5, s4)
    if "--listen-route" in argv:              # TEST 32: the DSP / model-database part of the routing (after key_listen / key_label)
        s5 = os.path.join(b, "floor2_s5.l6ia")
        rp = next((a.split("=", 1)[1] for a in argv if a.startswith("--route-part=")), "all")
        if rp != "arm":
            bf.run(os.path.join(HERE, "stage_listen_route.py"), s4, s5, f"--part={rp}")
            os.replace(s5, s4)
    if "--tree-test" in argv:                # TEST 10F: 10B + the filters' tree/sub entries (docs/GATE_KEY_TEST10F.md)
        assert "--bus-peek" in argv and not any(f in argv for f in ("--key-filters", "--relayout-test", "--move-test",
                                                                    "--blob-test", "--nomap-test"))
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_keyfilt.py"), s4, s5, "--tree-only")
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY6_TEST.hxf", "_GATEKEY10F_TEST.hxf")
    if "--nomap-test" in argv:                # TEST 10E: 10C without the knob map and root defaults (docs/GATE_KEY_TEST10E.md)
        assert "--bus-peek" in argv and not any(f in argv for f in ("--key-filters", "--relayout-test", "--move-test",
                                                                    "--blob-test"))
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_keyfilt.py"), s4, s5, "--no-map")
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY6_TEST.hxf", "_GATEKEY10E_TEST.hxf")
    if "--blob-test" in argv:                 # TEST 12A: build 11 without its Entry 0/4 changes (docs/GATE_KEY_TEST12A.md;
                                              # was 10C, build 9's, before stage_gate_keyfilt got member_table())
        assert "--bus-peek" in argv and not any(f in argv for f in ("--key-filters", "--relayout-test", "--move-test"))
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_keyfilt.py"), s4, s5, "--blob-only")
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY6_TEST.hxf", "_GATEKEY12A_TEST.hxf")
    if "--move-test" in argv:                 # TEST 10B: build 6 + the key filters' member move only (docs/GATE_KEY_TEST10B.md)
        assert "--bus-peek" in argv and "--key-filters" not in argv and "--relayout-test" not in argv
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_keyfilt.py"), s4, s5, "--move-only")
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY6_TEST.hxf", "_GATEKEY10B_TEST.hxf")
    if "--relayout-test" in argv:             # TEST 10A: build 6 + the gate blob in the stock layout only (docs/GATE_KEY_TEST10A.md)
        assert "--bus-peek" in argv and "--key-filters" not in argv, "--relayout-test builds on --bus-peek alone"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_relayout.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace("_GATEKEY6_TEST.hxf", "_GATEKEY10A_TEST.hxf")
    if "--gate-key-multi" in argv:           # TEST 4: any number of DI-keyed Hard Gates per DSP (docs/GATE_KEY_TEST4.md)
        assert menu and "--gate-key" not in argv and "--gate-key-test" not in argv, \
            "--gate-key-multi builds on --phones-menu and replaces --gate-key"
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_gate_key2.py"), s4, s5, "--multi")
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace(".hxf", "_GATEKEY4_TEST.hxf")
    if "--gate-key-test" in argv:             # TEST: Hard Gate Mono keyed by the guitar, path 1 (docs/GATE_KEY_TEST.md)
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "test_gate_key.py"), stock)
        bf.run(os.path.join(HERE, "stage_gate_key.py"), s4, s5)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace(".hxf", "_GATEKEY_TEST.hxf")
    if "--tag" in argv:                       # build tag on the boot screen and in Global Settings (docs/BUILD_TAG.md)
        tag = argv[argv.index("--tag") + 1]
        s5 = os.path.join(b, "floor2_s5.l6ia")
        bf.run(os.path.join(HERE, "stage_build_tag.py"), s4, s5, "--tag", tag)
        os.replace(s5, s4)
        if "-o" not in argv:
            out = out.replace(".hxf", "_" + "".join(c if c.isalnum() else "-" for c in tag) + ".hxf")
    v = bf.run(os.path.join(TOOLS, "l6ia_verify.py"), s4)
    assert "ALL OK" in v
    bf.slots(s4)
    bf.run(os.path.join(HERE, "test_arm_guards.py"))          # (the 13-cap rule set; 16 differs by the constant)
    bf.run(os.path.join(HERE, "test_ir_title.py"))
    if "--save-guard" in argv:
        bf.run(os.path.join(HERE, "test_save_guard.py"))
    if "--load-guard" in argv:
        bf.run(os.path.join(HERE, "test_load_guard.py"))
    if "--hook-probe" in argv:
        bf.run(os.path.join(HERE, "test_probe.py"))
    if "--flow-guard" in argv:
        bf.run(os.path.join(HERE, "test_flow_guard.py"))
    if "--clip-guard" in argv:
        bf.run(os.path.join(HERE, "test_clip_guard.py"))
    if "--excl-listen" in argv:
        bf.run(os.path.join(HERE, "test_excl_guard.py"))
    if "--excl-notify" in argv:
        bf.run(os.path.join(HERE, "test_notify_guard.py"))
    if "--listen-table" in argv:
        bf.run(os.path.join(HERE, "test_listen_table.py"))
    if "--assign-guard" in argv:
        bf.run(os.path.join(HERE, "test_assign_guard.py"))
    if "--clear-listen" in argv:
        bf.run(os.path.join(HERE, "test_clear_listen.py"))
    if "--listen-warn" in argv:
        bf.run(os.path.join(HERE, "test_listen_warn.py"))
    if "--listen-out" in argv:
        bf.run(os.path.join(HERE, "test_listen_out.py"))
    if "--listen-route" in argv:
        bf.run(os.path.join(HERE, "test_listen_route_arm.py"))
        bf.run(os.path.join(HERE, "test_listen_store_arm.py"))   # hooks W (GK32K) and B (GK32L)
    rep = bf.report(s0, s4)
    print(rep)
    open(os.path.join(b, "CHANGES_NAM2.txt" if os.environ.get("NAM_555_VARIANT", "hybrid") == "hybrid" else
                      f"CHANGES_NAM555_{os.environ['NAM_555_VARIANT'].upper()}.txt"), "w").write(rep + "\n")
    bf.run(os.path.join(HERE, "floor_hxf.py"), "pack", s4, out, "--donor", stock)
    for f in (s1, s2, s3):
        os.remove(f)
    print(f"\nDone: {out}\nPersonal build. MD5 {hashlib.md5(open(out, 'rb').read()).hexdigest()}")


if __name__ == "__main__":
    main()
