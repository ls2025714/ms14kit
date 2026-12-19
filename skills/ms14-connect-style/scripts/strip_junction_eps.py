# -*- coding: utf-8 -*-
"""Remove visual junk left by the wire build: leftover junction endpoint objects.

The MultisimForge wire build represents multi-pin nets as:
  pin endpoints (CODPinComp with real coordinates)
  + for every net a "junction hub" endpoint placed at (0,0) whose ConnectList
    references all the pin endpoints of that net.
Those hub endpoints and their child clones are pure connectivity bookkeeping;
in a connect-style file (no wires) they are unreferenced leftover objects.
They are exactly the "floating dots" scattered over the schematic (mostly around (0,0)
and at stale positions like (342,279)).

This script deletes every endpoint object that:
  - is not referenced by any CIITLinkComp Connect1/Connect2, AND
  - is not referenced by any CIITPinConnectorComp ConnectList.
Keeps connector endpoints and real pin endpoints. Reports counts.

Usage: python strip_junction_eps.py <in.ms14> <out.ms14>
"""
import sys

sys.path.insert(0, r"C:\Users\ASUS\Desktop\play\tools\MultisimForge")
from multisimforge import xmlio  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
root = xmlio.load(src)

wire_refs = set()
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CIITLinkComp":
        wire_refs.add(it[0].get("Connect1"))
        wire_refs.add(it[0].get("Connect2"))
cl_refs = set()
for cc in root.iter("CIITPinConnectorComp"):
    for x in cc.findall("./ConnectList/Item"):
        if x.get("ID"):
            cl_refs.add(x.get("ID"))

removed = 0
par = {c: pq for pq in root.iter() for c in pq}
for it in list(root.iter("Item")):
    if len(it) and it[0].get("Class") == "CODPinComp":
        eid = it.get("ID")
        if eid not in wire_refs and eid not in cl_refs:
            par[it].remove(it)
            removed += 1

# ALSO: surviving pin endpoints still carry a stale ConnectList child of the wire-build
# "junction hub" structure (referencing other CODPinComp ids). Native pin endpoints
# reference the CIITPinConnectorComp instead. Strip every ConnectList child that
# points at a CODPinComp (i.e. dangling hub sibling links) from kept endpoints.
removed_cl = 0
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CODPinComp":
        c = it[0]
        cl = c.find("./ConnectList")
        if cl is not None:
            for x in list(cl):
                if x.get("Class") == "CODPinComp":
                    cl.remove(x)
                    removed_cl += 1
print("removed stale ConnectList hub links:", removed_cl)
print("endpoints total kept-refs: wires=%d pins=%d | removed orphan endpoints: %d"
      % (len(wire_refs), len(cl_refs), removed))
# orphan node-text objects (empty-output CODNodeTextComp not referenced by any wire NodeText)
nt_refs = set()
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CIITLinkComp":
        if it[0].get("NodeText"):
            nt_refs.add(it[0].get("NodeText"))
removed_nt = 0
for it in list(root.iter("Item")):
    if len(it) and it[0].get("Class") == "CODNodeTextComp" and it.get("ID") not in nt_refs:
        par[it].remove(it)
        removed_nt += 1
print("removed orphan CODNodeTextComp:", removed_nt)

xmlio.save(root, out)
print("saved", out)

