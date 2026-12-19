# -*- coding: utf-8 -*-
"""Build the final pure-connect-style .ms14 from a wire-style build file.

  build\\<name>.ms14  --(convert_to_conn.py: keep=0, skipnets empty)-->  tmp xml
                     --(move connector endpoints into ReferencedComponents + CiCircuit refs)--> out

Every pin of every net (including power nets) gets its own CVirtualConnector named
after the net, wired with a zero-length stub; all original wires are removed.

Usage: python make_connect_final.py <build.ms14> <out.ms14>
"""
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = r"C:\Users\ASUS\Desktop\play\tools\multisim-mcp"
BC = os.path.dirname(os.path.abspath(__file__))
CONV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "convert_to_conn.py")
sys.path.insert(0, r"C:\Users\ASUS\Desktop\play\tools\MultisimForge")
from multisimforge import xmlio  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
root = xmlio.load(src)

# ---- pre-pass: rename design nets whose name collides with a hidden power-pin name ----
# e.g. D3/D4/D6/D8: wired net "vcc" + hidden 74LS00 VCC pins. A connector named "vcc"
# merges with the implicit hidden-pin VCC net (Multisim treats it as the global power net),
# which changes the baseline grouping. Rename those connectors to "<name>_net".
par = {c: pq for pq in root.iter() for c in pq}
ep_objs = set(it.get("ID") for it in root.iter("Item") if len(it) and it[0].get("Class") == "CODPinComp")
port_hidden, port_pinname, port_ep = {}, {}, {}
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CIITPinSymbolComp" and it[0].get("PortID"):
        pid = it[0].get("PortID")
        hidden = False
        a = par.get(it)
        while a is not None:
            if a.tag == "HiddenPins":
                hidden = True
            a = par.get(a)
        names = [x.get("Output") for x in it.iter("CIITPinSymTextCompName")]
        port_hidden[pid] = hidden
        port_pinname[pid] = names[0] if names else None
        for cc in it.iter("CIITPinConnectorComp"):
            ids = [x.get("ID") for x in cc.findall("./ConnectList/Item")]
            if ids:
                port_ep.setdefault(pid, ids[0])


def strip_prefix(s):
    return s[4:] if s and s.startswith("&ASC") else (s or "")


for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CiNode":
        pids = [x.get("CiID") for x in it[0].findall("./Ports/Item")]
        real = [p for p in pids if not port_hidden.get(p) and port_ep.get(p) in ep_objs]
        hidden_names = set(strip_prefix(port_pinname.get(p)).lower() for p in pids if port_hidden.get(p))
        short = strip_prefix(it[0].get("LocalName"))
        if real and hidden_names and short.lower() in hidden_names:
            new_name = "&ASC" + short + "_net"
            print("NET RENAME (hidden-pin collision): %s -> %s" % (it[0].get("LocalName"), new_name))
            it[0].set("LocalName", new_name)

tmp = tempfile.mkdtemp(prefix="connfinal_", dir=os.path.join(ROOT, "tmp"))
x1 = os.path.join(tmp, "in.xml")
x2 = os.path.join(tmp, "out.xml")
with open(x1, "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode"))

env = dict(os.environ)
env.pop("CONV_KEEPWIRES", None)
env.pop("CONV_SKIPNETS", None)
env.pop("CONV_NOWIRE", None)
env.pop("CONV_ONLYNET", None)
env["CONV_SKIPNETS"] = ""
env["CONV_NOWIRENM"] = "1"     # stub wires must not inherit the template wire's NetModifier (D2/D7!)
env["CONV_REQUIRE_EP"] = "1"   # skip pins whose ConnectList endpoint has no CODPinComp object
r = subprocess.run([sys.executable, CONV, x1, x2], env=env, capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
for line in (r.stdout or "").strip().splitlines()[-8:]:
    print("conv|", line)
if r.returncode != 0 or not os.path.exists(x2):
    print(r.stderr[-1200:])
    sys.exit(1)

root2 = ET.parse(x2).getroot()

# ---- repair 1: connector endpoints go to CODComposite/ReferencedComponents ----
objects = refcomp = None
for el in root2.iter():
    if el.get("Class") == "CODComposite":
        for c in el:
            if c.tag == "Objects":
                objects = c
            elif c.tag == "ReferencedComponents":
                refcomp = c
        break
assert objects is not None
if refcomp is None:
    par = {c: pq for pq in root2.iter() for c in pq}
    comp = par[objects]
    refcomp = comp.makeelement("ReferencedComponents", {})
    comp.insert(list(comp).index(objects) + 1, refcomp)

ep_ids = set()
for it in root2.iter("Item"):
    if len(it) and it[0].get("Class") == "CVirtualConnector":
        for cc2 in it.iter("CIITPinConnectorComp"):
            for x in cc2.findall("./ConnectList/Item"):
                if x.get("ID"):
                    ep_ids.add(x.get("ID"))
moved = 0
for it in list(objects):
    if it.get("ID") in ep_ids:
        objects.remove(it)
        refcomp.append(it)
        moved += 1
print("moved endpoints", moved, "of", len(ep_ids))

# ---- repair 2: CiCircuit.Nodes / Components rebuilt from real items ----
circuit = None
for it in root2.iter("Item"):
    if len(it) and it[0].get("Class") == "CiCircuit":
        circuit = it
        break
cc = circuit[0]
node_ids, comp_ids = [], []
for it in root2.iter("Item"):
    if len(it) == 0:
        continue
    cl = it[0].get("Class")
    if cl == "CiNode":
        node_ids.append(it.get("CiID"))
    elif cl == "CiComponent":
        comp_ids.append(it.get("CiID"))
for name, ids in (("Nodes", node_ids), ("Components", comp_ids)):
    lst = None
    for c in cc:
        if c.tag == name:
            lst = c
            break
    for x in list(lst):
        lst.remove(x)
    for i in ids:
        e = lst.makeelement("Item", {})
        e.set("CiID", i)
        lst.append(e)
    print("  CiCircuit.%s -> %d" % (name, len(ids)))

# ---- step: normalize connector glyph geometry to the native test.ms14 layout ----
# (template connector has its pin symbol rotated -90 deg, so the little lead line ends up
# vertical and the diamond diagonal -> looks like a bare dot; see fix_conn_geometry.py)
GEOM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fix_conn_geometry.py")
LEAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "add_conn_lead.py")
pre_geo = os.path.join(tmp, "pre_geo.ms14")
geo_out = os.path.join(tmp, "geo.ms14")
xmlio.save(root2, pre_geo)
rg = subprocess.run([sys.executable, GEOM, pre_geo, geo_out], capture_output=True, text=True,
                    encoding="utf-8", errors="replace")
print((rg.stdout or "").strip().splitlines()[-1] if rg.stdout else "", "| geo rc", rg.returncode)
if rg.returncode != 0 or not os.path.exists(geo_out):
    print(rg.stderr[-800:])
    sys.exit(1)
# ---- step: give every connector a visible short lead wire (like test.ms14: 18+ units) ----
rl = subprocess.run([sys.executable, LEAD, geo_out, out, "18"], capture_output=True, text=True,
                    encoding="utf-8", errors="replace")
print((rl.stdout or "").strip().splitlines()[-2] if rl.stdout else "", "| lead rc", rl.returncode)
if rl.returncode != 0 or not os.path.exists(out):
    print(rl.stderr[-800:])
    sys.exit(1)

# ---- step: normalize connector endpoint objects to native shape ----
# (endpoint template was a wire-build junction hub: stale ConnectList children + hub transform
#  render as floating dots; strip both, set Mobility/Pen-Style like native pin endpoints)
CLEAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clean_conn_eps.py")
mid = os.path.join(tmp, "lead.ms14")
import shutil  # noqa: E402
shutil.copyfile(out, mid)
rc = subprocess.run([sys.executable, CLEAN, mid, out], capture_output=True, text=True,
                    encoding="utf-8", errors="replace")
print((rc.stdout or "").strip().splitlines()[-2] if rc.stdout else "", "| epclean rc", rc.returncode)
if rc.returncode != 0 or not os.path.exists(out):
    print(rc.stderr[-800:])
    sys.exit(1)

# ---- step: remove wire-build leftovers (orphan junction hub endpoints, node texts) ----
STRIP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "strip_junction_eps.py")
shutil.copyfile(out, mid)
rs = subprocess.run([sys.executable, STRIP, mid, out], capture_output=True, text=True,
                    encoding="utf-8", errors="replace")
print((rs.stdout or "").strip().splitlines()[-3:] if rs.stdout else "", "| strip rc", rs.returncode)
if rs.returncode != 0 or not os.path.exists(out):
    print(rs.stderr[-800:])
    sys.exit(1)
print("saved", out, os.path.getsize(out))

