# -*- coding: utf-8 -*-
"""Clean cloned connector endpoint objects (CODPinComp) to native shape.

convert_to_conn.py cloned its endpoint template from a wire-build *junction hub*
endpoint. Those carry:
  - a child <ConnectList> referencing (later deleted) hub child endpoints -> floating dots
  - stale Transformer-M20/M21 pointing at the old hub position
  - Mobility=0 / Pen-Style=0 / Pen-Color=255 (native pin endpoints use Mobility=1,
    Pen-Style=5, Pen-Color=0 and no transform)
This script normalizes every connector endpoint to the native layout.

Usage: python clean_conn_eps.py <in.ms14> <out.ms14>
"""
import sys

sys.path.insert(0, r"C:\Users\ASUS\Desktop\play\tools\MultisimForge")
from multisimforge import xmlio  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
root = xmlio.load(src)

conn_eps = set()
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CVirtualConnector":
        for cc in it.iter("CIITPinConnectorComp"):
            for x in cc.findall("./ConnectList/Item"):
                if x.get("ID"):
                    conn_eps.add(x.get("ID"))

n = 0
for it in root.iter("Item"):
    if it.get("ID") in conn_eps and len(it) and it[0].get("Class") == "CODPinComp":
        c = it[0]
        cl = c.find("./ConnectList")
        if cl is not None:
            for x in list(cl):
                cl.remove(x)
        for k in ("Transformer-M00", "Transformer-M01", "Transformer-M10",
                  "Transformer-M11", "Transformer-M20", "Transformer-M21"):
            c.attrib.pop(k, None)
        c.set("Mobility", "1")
        c.set("Pen-Style", "5")
        c.set("Pen-Color", "0")
        c.attrib.pop("PenColor", None)
        n += 1
print("cleaned connector endpoints:", n, "of", len(conn_eps))
xmlio.save(root, out)
print("saved", out)

