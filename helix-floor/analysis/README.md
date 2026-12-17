# Analysis tools (read-only)

Tools used to map the Floor firmware while building the gate-key features. They only read `.hxf` / `.l6ia`
files and print; none of them writes firmware. Run with the repo's venv from anywhere:

```bash
<repo>/.venv/bin/python <repo>/helix-floor/analysis/<tool>.py ...
```

Use full paths (`<repo>` = this checkout): a permission allowlist can then allow exactly this form
(all tools except `armdump.py`, which writes files).

| Tool | What it shows |
|---|---|
| `blobdump.py [--model NAME] <files...>` | a model blob (default Hard Gate Mono): tree, init records, sub list, map nodes, D/E tables, map header |
| `ediff.py <a> <b>` | what differs between two builds: entries, Entry 5 blobs, Blob 0 composites (the gate in full) |
| `composite.py <file> <id hex...>` | Blob 0 composites member by member (type, enable, flags, in/out buffers, init, memory) |
| `b0survey.py <file>` | all composites: header word 1 vs buffer count; in-place members after no-input writers |
| `blobsurvey.py <file>` | all model blobs: map writer flags and pin kinds |
| `memcorr.py <file> [models...]` | block memory vs Entry 0 Table 1 / Table 2 rows |
| `armxref.py [--hxf f] <hex...>` | literals in the main program equal to an address or constant |
| `armdump.py [--hxf f] --asm/--strings out` | main program listing or strings (write to a scratch folder) |
| `sharcdis.py [--hxf f] [--pm] <start> <end>` | SHARC disassembly via hxtra's `visa_dis.py` (ISA with `--pm`, else VISA) |
| `globals_table.py` | the whole Global Settings menu: id, label, type, default, range or option names, per page and knob |
| `globals_pages.py <addr hex> <count>` | one category's menu page table: six setting ids per page, with labels |
| `globals_limits.py <id...> [-t]` | a setting id's type, default, min and max, by emulating the firmware's limits function |
| `globals_names.py <id...>` | the strings a setting's case in the value formatter loads |

The stock file defaults to `~/Code/Helix_Floor_v3.80.0_0x7d01f5efb.hxf` (override with `HELIX_STOCK`).
Useful addresses and the formats these tools decode: `../docs/MAP_SETUP.md`, `../docs/GATE_KEY_TEST*.md`.

The `globals_*` tools rebuild the Helix Floor settings table in fretwire (`crates/fretwire-protocol/src/settings.rs`,
`FLOOR_SETTINGS`) from the stock 3.80.0 file. Their output matches that table for all 54 menu settings; the Global
EQ ids (190-203) are not in the menu tables and come from HX Edit captures instead.
