# -*- coding: utf-8 -*-
"""Normalize cloned CVirtualConnector internal geometry to the native test.ms14 layout.

Why: the template connector (connect.ms14) has its pin symbol rotated -90 deg and its
diamond at (-5,-4) from the pin; after our placement the tiny lead line ends up vertical
and the diamond sits diagonally, so visually it reads as a stray dot instead of
pin --short lead-- diamond + label (like test.ms14).

Native test.ms14 layout (relative to the connector pin endpoint, i.e. the pin):
  pin symbol origin = (-5, 0), identity rotation; internal line 0..5 horizontal -> lead to pin
  outer diamond center = (-9, 0), 45 deg rotation
  label text = (-7, -23)
With root translation fixed at (tx-5, ty) the child offsets are:
  pin symbol (0,0) identity; rects (-4,0) rotated -45; text (-2,-23).

Usage: python fix_conn_geometry.py <in.ms14> <out.ms14>
"""
import sys

sys.path.insert(0, r"C:\Users\ASUS\Desktop\play\tools\MultisimForge")
from multisimforge import xmlio  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
root = xmlio.load(src)

ep_xy = {}
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CODPinComp":
        c = it[0]
        try:
            ep_xy[it.get("ID")] = (float(c.get("CenterX")), float(c.get("CenterY")))
        except (TypeError, ValueError):
            pass

n = 0
for it in root.iter("Item"):
    if not (len(it) and it[0].get("Class") == "CVirtualConnector"):
        continue
    vc = it[0]
    # connector pin endpoint -> target pin endpoint coordinate
    eid = None
    for cc in it.iter("CIITPinConnectorComp"):
        for x in cc.findall("./ConnectList/Item"):
            eid = x.get("ID")
            break
        if eid:
            break
    if eid not in ep_xy:
        print("skip (no endpoint coords):", it.get("ID"), eid)
        continue
    tx, ty = ep_xy[eid]
    # root: identity rotation, translation (tx-5, ty)
    for k, v in (("Transformer-M00", "1"), ("Transformer-M01", "0"), ("Transformer-M10", "0"),
                 ("Transformer-M11", "1"), ("Transformer-M20", str(tx - 5)), ("Transformer-M21", str(ty))):
        vc.set(k, v)
    for el in vc.iter():
        if el is vc:
            continue
        if el.tag == "CIITPinSymbolComp":
            for k, v in (("Transformer-M00", "1"), ("Transformer-M01", "0"), ("Transformer-M10", "0"),
                         ("Transformer-M11", "1"), ("Transformer-M20", "0"), ("Transformer-M21", "0")):
                el.set(k, v)
        elif el.tag == "CODRectComp":
            big = el.get("pt0X") == "-3"
            if big:
                for k, v in (("Transformer-M00", "0.707106709"), ("Transformer-M01", "-0.707106829"),
                             ("Transformer-M10", "0.707106829"), ("Transformer-M11", "0.707106709")):
                    el.set(k, v)
            else:
                for k, v in (("Transformer-M00", "0.883883417"), ("Transformer-M01", "-0.883883536"),
                             ("Transformer-M10", "0.883883536"), ("Transformer-M11", "0.883883417")):
                    el.set(k, v)
            el.set("Transformer-M20", "-4")
            el.set("Transformer-M21", "0")
        elif el.tag == "CIITSymTextCompName":
            for k, v in (("Transformer-M00", "1"), ("Transformer-M01", "0"), ("Transformer-M10", "0"),
                         ("Transformer-M11", "1"), ("Transformer-M20", "-2"), ("Transformer-M21", "-23")):
                el.set(k, v)
    n += 1
print("connectors normalized:", n)
xmlio.save(root, out)
print("saved", out)

