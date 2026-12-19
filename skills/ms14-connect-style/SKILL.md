---
name: ms14-connect-style
description: Convert wire-style Multisim 14 .ms14 circuits into pure connect style (every pin gets its own named CVirtualConnector + a real 18-unit lead wire, no pin-to-pin wires, same-name connectors merge nets), then verify in a fresh Multisim COM session (SimulationState=1 + netlist groups equal to the wire baseline). Use when the user asks for "connect 风格", "on-page connector 样式", "同名 connector 并网", converting .ms14 to label-style / connect-style, or debugging CVirtualConnector merge, floating red dots, or stub wires in .ms14 files.
---

# Multisim .ms14 Connect-Style Conversion

Turn a wire-style `.ms14` into the "connect" look (like NI's own test.ms14): each visible
pin gets its own `CVirtualConnector` (label = net name) placed 18 units away from the pin,
joined by a real short lead wire; all pin-to-pin wires are removed; same-name connectors
merge into one net inside Multisim.

## Environment (set in every shell)

```powershell
$root = "<multisim-mcp checkout>"          # has .venv (32-bit py + win32com + lxml) and tmp\
$py   = "$root\.venv\Scripts\python.exe"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH       = "<MultisimForge dir>"
$env:TEMP = "$root\tmp"; $env:TMP = "$root\tmp"    # else gen_py PermissionError
```

Requires: Multisim 14.3 (COM), `multisimforge` (xmlio), `multisim_mcp` (MultisimClient),
and a connector template pair `templates/conn_element.xml + conn_port1.xml + sym_conn.xml`
(from a native single-connector file like connect.ms14).

## Usage

```powershell
# 1) convert (full pipeline, all repairs included)
& $py scripts/make_connect_final.py <build.ms14> <out.ms14>
# env knobs inside: CONV_NOWIRENM=1, CONV_REQUIRE_EP=1, CONV_SKIPNETS=""

# 2) verify ONE file in a fresh Multisim session
Get-Process multisim -EA SilentlyContinue | Stop-Process -Force; Start-Sleep -m 500
& $py scripts/verify_one.py <out.ms14> <report.txt>     # prints STATE=1 ERR='' REPORT=...

# 3) verify many + compare to the wire baseline reports
& $py scripts/verify_all.py                              # VERIFY_SRC / VERIFY_REP overridable
& $py scripts/compare_rep2.py                            # CMP_REP / CMP_BASE overridable; prints ALL_OK
```

A file is DONE only when: fresh session `STATE=1`, report net groups (≥2 pins, ignore
single-pin nets) equal the wire baseline. One python process verifies exactly one file
(a second open_circuit in the same process crashes silently).

## Pipeline (what make_connect_final.py does)

1. Pre-pass rename: nets whose name equals a hidden power-pin name (e.g. `vcc` + 74LSxx
   hidden VCC pins) get connector name `<name>_net`, else Multisim merges them into the
   global power net and the grouping diverges from baseline.
2. `convert_to_conn.py`: delete all wires; clone per pin `CVirtualConnector+CiComponent+CiPort`
   + endpoint + stub wire (env `CONV_NOWIRENM=1` strips the wire's ElectricalObject,
   `CONV_REQUIRE_EP=1` skips pins with no endpoint object).
3. Move connector endpoints from `CODComposite/Objects` into `CODComposite/ReferencedComponents`
   (**the merge switch** — in Objects, Multisim does not recognize the connector).
4. Rebuild `CiCircuit/Nodes` and `CiCircuit/Components` from real items.
5. `fix_conn_geometry.py`: connector internal layout = native (pin symbol identity
   rotation, diamond at endpoint-(-9,0) 45°, label at (-7,-23)).
6. `add_conn_lead.py`: move each connector 18 units outward along the pin direction
   (component pin bbox centre → pin; Ground uses symbol graphics bbox centre) and make
   the stub wire 2 points. Zero-length stubs render as bare dots.
7. `clean_conn_eps.py`: normalize cloned endpoint objects (strip hub ConnectList children
   + stale transforms; Mobility=1, Pen-Style=5, Pen-Color=0).
8. `strip_junction_eps.py`: delete orphan junction-hub endpoints (30–280/file) and orphan
   CODNodeTextComp — these are the "floating red dots".

## Non-negotiable facts (debugged; do not re-test)

- Same-name connector merge works ONLY if the connector endpoint object lives in
  `ReferencedComponents`; `Objects` items are pure graphics.
- Connector without its own lead wire connects nothing (deleting all wires leaves only Ground).
- Cloned stub wire MUST NOT carry the template/source wire's
  `ModifierInfo NetModifier=NI_EWB_NET_NAME` — one stale name shorts the whole board
  (D2/D7 symptom: single net + SimulationState=0).
- `CDesignNetContainer` NetLabels/NetPropertyHandler are rebuilt by Multisim on open;
  writing them by hand is unnecessary.
- Visual QA: export via `client.get_circuit_image(png)`; red-glyph component analysis
  catches leftover floating dots (should be 0).

See also: full evidence and pitfalls in the ms14kit repo docs
(`PITFALLS.md` §10, `REBUILD_WORKFLOW.md` §9).
