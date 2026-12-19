# -*- coding: utf-8 -*-
"""Give every CVirtualConnector a visible short lead wire (like test.ms14).

In test.ms14 the connector is NOT sitting on the pin: its endpoint is 18..54 units away
from the pin endpoint, joined by a real wire (Points has 2+ items). Our converted files had
zero-length stubs, so only the tiny 5-unit glyph stem was visible -> "a bunch of dots".

This script moves each connector endpoint outwards from its pin by LEAD units along the
pin's outward direction (computed from the owning component's pin bounding-box centre;
single-pin parts such as Ground use the symbol graphics bbox centre), moves the connector
root accordingly and turns the stub wire into a real 2-point segment.

Usage: python add_conn_lead.py <in.ms14> <out.ms14> [lead=18]
"""
import sys

sys.path.insert(0, r"C:\Users\ASUS\Desktop\play\tools\MultisimForge")
from multisimforge import xmlio  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
LEAD = float(sys.argv[3]) if len(sys.argv) > 3 else 18.0
root = xmlio.load(src)

# ---- endpoint coordinates ----
ep_xy = {}
for it in root.iter("Item"):
    if len(it) and it[0].get("Class") == "CODPinComp":
        try:
            ep_xy[it.get("ID")] = (float(it[0].get("CenterX")), float(it[0].get("CenterY")))
        except (TypeError, ValueError):
            pass

# ---- CiPort / CiComponent / CiNode maps ----
port_comp = {}
comp_sym = {}
node_ports = {}
port_by_comp = {}
for it in root.iter("Item"):
    if len(it) == 0:
        continue
    cl = it[0].get("Class")
    if cl == "CiPort":
        port_comp[it.get("CiID")] = it[0].get("Component")
        port_by_comp.setdefault(it[0].get("Component"), []).append(it.get("CiID"))
    elif cl == "CiComponent":
        comp_sym[it.get("CiID")] = it[0].get("SymCompID")
    elif cl == "CiNode":
        node_ports[it.get("CiID")] = [x.get("CiID") for x in it[0].findall("./Ports/Item")]

# ---- symbol items (graphics) for single-pin parts ----
sym_item = {}
for it in root.iter("Item"):
    if it.get("ID") and len(it) > 0:
        sym_item.setdefault(it.get("ID"), it)


def symbol_graphic_center(symcomp_id):
    it = sym_item.get(symcomp_id)
    if it is None:
        return None
    s = it[0]
    try:
        rx = float(s.get("Transformer-M20") or 0)
        ry = float(s.get("Transformer-M21") or 0)
    except ValueError:
        rx = ry = 0.0
    xs, ys = [], []
    for el in it.iter():
        if el.tag in ("CODRectComp", "CODLineComp", "CODEllipseComp", "CODPolygonComp", "CODArcComp"):
            try:
                tx = float(el.get("Transformer-M20") or 0)
                ty = float(el.get("Transformer-M21") or 0)
            except ValueError:
                tx = ty = 0.0
            for kx, ky in (("pt0X", "pt0Y"), ("pt1X", "pt1Y"), ("CenterX", "CenterY"),
                           ("ptCenterX", "ptCenterY")):
                if el.get(kx) is not None and el.get(ky) is not None:
                    try:
                        xs.append(float(el.get(kx)) + tx + rx)
                        ys.append(float(el.get(ky)) + ty + ry)
                    except ValueError:
                        pass
    if not xs:
        return None
    return (sum(xs) / len(xs), sum(ys) / len(ys))


# ---- collect connectors: (connector item, wire item, connector endpoint id, pin xy, pin comp id) ----
wires = [it for it in root.iter("Item") if len(it) and it[0].get("Class") == "CIITLinkComp"]
wire_by_ep = {}
for w in wires:
    lc = w[0]
    wire_by_ep.setdefault(lc.get("Connect1"), []).append(w)
    wire_by_ep.setdefault(lc.get("Connect2"), []).append(w)

conns = []
for it in root.iter("Item"):
    if not (len(it) and it[0].get("Class") == "CVirtualConnector"):
        continue
    cid = it[0].get("CiComponent")
    # connector's CiPort -> CiNode -> other port (the pin port)
    cports = port_by_comp.get(cid, [])
    if len(cports) != 1:
        print("skip: connector port count", len(cports), it.get("ID"))
        continue
    cport = cports[0]
    pport = None
    for nid, ports in node_ports.items():
        if cport in ports:
            others = [x for x in ports if x != cport]
            pport = others[0] if len(others) == 1 else None
            break
    if pport is None:
        print("skip: no pin port", it.get("ID"))
        continue
    pin_comp = port_comp.get(pport)
    # connector endpoint
    eid = None
    for cc in it.iter("CIITPinConnectorComp"):
        for x in cc.findall("./ConnectList/Item"):
            eid = x.get("ID")
            break
        if eid:
            break
    if eid is None or eid not in ep_xy:
        print("skip: endpoint", it.get("ID"), eid)
        continue
    # the wire joining connector endpoint to the pin endpoint
    w = None
    pin_ep = None
    for cand in wire_by_ep.get(eid, []):
        c1, c2 = cand[0].get("Connect1"), cand[0].get("Connect2")
        other = c2 if c1 == eid else c1
        if other in ep_xy:
            w = cand
            pin_ep = other
            break
    if w is None:
        print("skip: no stub wire", it.get("ID"))
        continue
    conns.append(dict(item=it, wire=w, eid=eid, pin_xy=ep_xy[pin_ep], pin_ep=pin_ep, comp=pin_comp))

# ---- group by component -> bbox centre of its pins ----
by_comp = {}
for c in conns:
    by_comp.setdefault(c["comp"], []).append(c)

moved = 0
for comp, lst in by_comp.items():
    xs = [c["pin_xy"][0] for c in lst]
    ys = [c["pin_xy"][1] for c in lst]
    if len(lst) > 1:
        cx = (min(xs) + max(xs)) / 2.0
        cy = (min(ys) + max(ys)) / 2.0
    else:
        ctr = symbol_graphic_center(comp_sym.get(comp))
        if ctr is None:
            cx, cy = lst[0]["pin_xy"]
        else:
            cx, cy = ctr
    for c in lst:
        px, py = c["pin_xy"]
        dx, dy = px - cx, py - cy
        if abs(dx) >= abs(dy) and dx != 0:
            dirx, diry = (1.0 if dx > 0 else -1.0), 0.0
        elif dy != 0:
            dirx, diry = 0.0, (1.0 if dy > 0 else -1.0)
        else:
            dirx, diry = 0.0, -1.0  # degenerate: single pin at symbol centre -> up
        nx, ny = px + dirx * LEAD, py + diry * LEAD
        # connector endpoint object
        eid = c["eid"]
        for it in root.iter("Item"):
            if it.get("ID") == eid and len(it) and it[0].get("Class") == "CODPinComp":
                it[0].set("CenterX", ("%g" % nx))
                it[0].set("CenterY", ("%g" % ny))
                break
        # connector root (pin symbol stays identity: pin at root+(5,0))
        vc = c["item"][0]
        vc.set("Transformer-M20", "%g" % (nx - 5))
        vc.set("Transformer-M21", "%g" % ny)
        # wire: real 2-point segment connector-endpoint -> pin-endpoint
        pts = c["wire"][0].find("./Points")
        for x in list(pts):
            pts.remove(x)
        p1 = pts.makeelement("Item", {"X": "%g" % nx, "Y": "%g" % ny})
        p2 = pts.makeelement("Item", {"X": "%g" % px, "Y": "%g" % py})
        pts.append(p1)
        pts.append(p2)
        moved += 1

print("connectors given a lead wire:", moved, "of", len(conns))
xmlio.save(root, out)
print("saved", out)

