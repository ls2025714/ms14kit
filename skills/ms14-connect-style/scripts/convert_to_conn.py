# -*- coding: utf-8 -*-
"""Convert a built wire-style .ms14.xml into CVirtualConnector label style.

Usage: python convert_to_conn.py <src.ms14.xml> <out.ms14.xml>

For every pin of every net (CiNode): clone a CVirtualConnector (from templates/conn_*),
name it after the net, place its endpoint on the pin endpoint coordinate, wire it with a
zero-length link (like the user's fig37 template). Remove all original wires.
"""
import copy
import os
import sys

from lxml import etree

T = r"C:\Users\ASUS\Desktop\play\tools\multisim-mcp\templates"
SRC, OUT = sys.argv[1], sys.argv[2]

tree = etree.parse(SRC)
root = tree.getroot()

tpl_ci = etree.parse(os.path.join(T, "conn_element.xml")).getroot()
tpl_vc = etree.parse(os.path.join(T, "sym_conn.xml")).getroot()
tpl_pt = etree.parse(os.path.join(T, "conn_port1.xml")).getroot()

tpl_ci_id = tpl_ci.get("CiID")
TPL_NAME = tpl_ci.find("./CiComponent").get("LocalName")  # e.g. &ASC1 or &ASCa
print("template connector name:", TPL_NAME)
tpl_pt_id = tpl_pt.get("CiID")
print("template CiComponent CiID", tpl_ci_id, "port", tpl_pt_id)

# anchors from template transforms
vc_el = tpl_vc.find("./CVirtualConnector")
print("root transformer", vc_el.get("Transformer-M20"), vc_el.get("Transformer-M21"))
for ps in tpl_vc.iter("CIITPinSymbolComp"):
    print("pin sym transformer", ps.get("Transformer-M20"), ps.get("Transformer-M21"),
          "ptCenter", ps.find(".//CIITPinConnectorComp").get("ptCenterX") if ps.find(".//CIITPinConnectorComp") is not None else "?")

# ---------------- maps from the source file ----------------
items = list(root.iter("Item"))

# endpoints with real coordinates: Item ID -> (x,y)
ep_coords = {}
ep_item_tmpl = None
for it in items:
    c = it.find("./CODPinComp")
    if c is not None and c.get("CenterX") is not None and it.get("ID"):
        try:
            ep_coords[it.get("ID")] = (int(c.get("CenterX")), int(c.get("CenterY")))
        except Exception:
            pass
        if ep_item_tmpl is None:
            ep_item_tmpl = it

print("endpoints with coords:", len(ep_coords), "tmpl ep", ep_item_tmpl.get("ID") if ep_item_tmpl is not None else None)

# CiPort id -> element
port_by_id = {}
comp_by_id = {}
for it in items:
    p = it.find("./CiPort")
    if p is not None and it.get("CiID"):
        port_by_id[it.get("CiID")] = p
    c = it.find("./CiComponent")
    if c is not None and it.get("CiID"):
        comp_by_id[it.get("CiID")] = c

# port id -> pin symbol (CIITPinSymbolComp) (PortID attr)
pin_sym_by_port = {}
for ps in root.iter("CIITPinSymbolComp"):
    pid = ps.get("PortID")
    if pid and not any(a.tag == "HiddenPins" for a in ps.iterancestors()):
        pin_sym_by_port.setdefault(pid, ps)


def pin_endpoint(pid):
    """pins whose CIITPinSymbolComp.PortID matches the CiPort id -> ConnectList endpoint id."""
    ps = pin_sym_by_port.get(pid)
    if ps is None:
        return None
    for cc in ps.iter("CIITPinConnectorComp"):
        cl = cc.find("./ConnectList")
        if cl is not None:
            for x in cl.findall("./Item"):
                return x.get("ID")
    return None


def pin_xy(pid):
    """fallback coordinate: symbol transform + pin connector ptCenter."""
    ps = pin_sym_by_port.get(pid)
    if ps is None:
        return None
    cc = next(ps.iter("CIITPinConnectorComp"), None)
    if cc is None:
        return None
    try:
        px = float(cc.get("ptCenterX"))
        py = float(cc.get("ptCenterY"))
    except (TypeError, ValueError):
        return None
    sy = ps
    while sy is not None and sy.tag != "CIITSymbolComp":
        sy = sy.getparent()
    if sy is None:
        return None
    try:
        tx = float(sy.get("Transformer-M20") or 0)
        ty = float(sy.get("Transformer-M21") or 0)
    except ValueError:
        return None
    return int(round(tx + px)), int(round(ty + py))


# nets: CiNode -> (name, [port ids])
nets = []
for it in items:
    n = it.find("./CiNode")
    if n is not None:
        name = (n.get("LocalName") or "").replace("&ASC", "")
        pids = [x.get("CiID") for x in n.find("./Ports").findall("./Item")]
        nets.append((name, pids, it))

print("nets:", [(n, len(p)) for n, p, _ in nets])

# find container to append items: parent of an existing CiComponent item
some_comp_item = next(it for it in items if it.find("./CiComponent") is not None)
container = some_comp_item.getparent()
print("container tag:", container.tag)

# template wire item: clone from an existing CIITLinkComp item of source (before removal)
wire_tmpl = None
for it in items:
    if it.find("./CIITLinkComp") is not None:
        wire_tmpl = it
        break
# drawing objects (connector symbol / endpoint / wire) go to the Objects container (NOT Elements)
OBJECTS = wire_tmpl.getparent() if wire_tmpl is not None else container
print("OBJECTS container:", OBJECTS.tag, "children", len(OBJECTS))

# ---------------- helpers ----------------
counter = [996500000]


def nid():
    counter[0] += 1
    return str(counter[0])


# anchors from template transforms (root + pin symbol + pin connector centre)
_vroot = tpl_vc.find("./CVirtualConnector")
_vps = next(tpl_vc.iter("CIITPinSymbolComp"))
_vcc = next(_vps.iter("CIITPinConnectorComp"))
ROOT_ORIG = (float(_vroot.get("Transformer-M20")), float(_vroot.get("Transformer-M21")))
PIN_TR = (float(_vps.get("Transformer-M20")), float(_vps.get("Transformer-M21")))
PTC = (float(_vcc.get("ptCenterX")), float(_vcc.get("ptCenterY")))
INNER = (PIN_TR[0] + PTC[0], PIN_TR[1] + PTC[1])   # pin offset inside the connector root
ANCHOR = (ROOT_ORIG[0] + INNER[0], ROOT_ORIG[1] + INNER[1])
print("anchor:", ANCHOR, "inner:", INNER)


def clone_connector(name, target_ep_id, tx, ty, nodeitem=None):
    ci2 = copy.deepcopy(tpl_ci)
    vc2 = copy.deepcopy(tpl_vc)
    pt2 = copy.deepcopy(tpl_pt)

    idmap = {}
    for e in (ci2, vc2, pt2):
        for el in e.iter():
            for k, v in el.attrib.items():
                if not v:
                    continue
                if k == "ID" and v.isdigit() and v not in idmap:
                    idmap[v] = nid()
                elif k == "PortID" and v.isdigit() and v not in idmap:
                    idmap[v] = nid()
    for e in (ci2, vc2, pt2):
        for el in e.iter():
            for k, v in list(el.attrib.items()):
                if v in idmap:
                    el.set(k, idmap[v])

    newci = nid()
    newport = idmap[tpl_pt_id]
    ci2.set("CiID", newci)
    ci_el = ci2.find("./CiComponent")
    ci_el.set("LocalName", "&ASC" + name)
    vc2.find("./CVirtualConnector").set("CiComponent", newci)
    pt2.set("CiID", newport)
    pt2.find("./CiPort").set("Component", newci)

    # rename visible text & template name references
    for el in vc2.iter():
        for k, v in list(el.attrib.items()):
            if v == TPL_NAME:
                el.set(k, "&ASC" + name)

    # move connector: only the root transform, so that endpoint -> (tx,ty)
    vcel = vc2.find("./CVirtualConnector")
    vcel.set("Transformer-M20", str(int(round(tx - INNER[0]))))
    vcel.set("Transformer-M21", str(int(round(ty - INNER[1]))))

    # rewrite Circuit refs (template file's circuit) to this file's circuit id
    tgt_circuit = None
    for it in items:
        n = it.find("./CiNode")
        if n is not None:
            tgt_circuit = n.get("Circuit")
            break
    for e in (ci2, vc2, pt2):
        for el in e.iter():
            if el.get("Circuit") is not None and tgt_circuit is not None:
                el.set("Circuit", tgt_circuit)
            if el.get("InstanceID") is not None:
                import uuid as _uuid
                el.set("InstanceID", "{%s}" % str(_uuid.uuid4()).upper())

    # new endpoint object for connector pin
    ep = copy.deepcopy(ep_item_tmpl)
    eid = nid()
    ep.set("ID", eid)
    c = ep.find("./CODPinComp")
    c.set("CenterX", str(tx))
    c.set("CenterY", str(ty))

    # point the connector pin ConnectList at the fresh endpoint
    psym = None
    for elem in vc2.iter("CIITPinSymbolComp"):
        psym = elem
        break
    for cc in (psym.iter("CIITPinConnectorComp") if psym is not None else []):
        cl = cc.find("./ConnectList")
        if cl is not None:
            for x in list(cl):
                cl.remove(x)
            x = etree.SubElement(cl, "Item")
            x.set("ID", eid)
            x.set("Class", "CODPinComp")

    # wire: clone template wire, set two connect ids, one point
    w = copy.deepcopy(wire_tmpl)
    w.set("ID", nid())
    lc = w.find("./CIITLinkComp")
    if os.environ.get("CONV_NOWIRENM") == "1":
        e0 = lc.find("./ElectricalObject")
        if e0 is not None:
            lc.remove(e0)
    lc.set("Connect1", eid)
    lc.set("Connect2", target_ep_id)
    for a in ("Node", "NodeText"):
        lc.attrib.pop(a, None)
    pts = lc.find("./Points")
    for x in list(pts):
        pts.remove(x)
    p = etree.SubElement(pts, "Item")
    p.set("X", str(tx))
    p.set("Y", str(ty))
    p2 = etree.SubElement(pts, "Item")
    p2.set("X", str(tx))
    p2.set("Y", str(ty))

    # NetModifier -> auto (leave as is if missing)
    # make every GUID in the clone unique (only when GUIDFIX=1)
    import uuid as _uuid2
    for e in ((ci2, vc2, pt2, w) if os.environ.get("GUIDFIX") == "1" else ()):
        for el in e.iter():
            for k, v in list(el.attrib.items()):
                if v and len(v) == 38 and v.startswith("{") and v.endswith("}"):
                    el.set(k, "{%s}" % str(_uuid2.uuid4()).upper())

    # append: CiComponent/CiPort data -> Elements; drawing objects -> Objects
    container.append(ci2)
    container.append(pt2)
    OBJECTS.append(vc2)
    OBJECTS.append(ep)
    if os.environ.get("CONV_NOWIRE") != "1":
        OBJECTS.append(w)

    return newci, newport


# find a "Components" list like refs container
comps_list = None
for e in root.iter():
    if e.tag == "Components":
        comps_list = e
        break
print("Components list found:", comps_list is not None)

# ---------------- transform ----------------
# 1) remove old wires (CIITLinkComp items) 鈥?unless CONV_KEEPWIRES=1 (label-only mode)
removed = 0
if os.environ.get("CONV_KEEPWIRES") == "1":
    print("KEEPWIRES: old wires kept")
else:
    for it in list(root.iter("Item")):
        if it.find("./CIITLinkComp") is not None:
            it.getparent().remove(it)
            removed += 1
    print("removed wires", removed)

# 2) add connector per pin
made = 0
skipped_hidden = 0
skipped_noref = 0
LIMIT = int(os.environ.get("CONV_LIMIT", "0") or "0")
CREATED = {}
ONEPER = os.environ.get("CONV_PERNET") == "1"
DONE_NETS = set()
ONLYNET = os.environ.get("CONV_ONLYNET", "")
MINPORTS = int(os.environ.get("CONV_MINPORTS", "0") or "0")
SKIPNETS = set(x.strip() for x in os.environ.get("CONV_SKIPNETS", "").split(",") if x.strip())
for name, pids, nodeitem in nets:
    if name in SKIPNETS:
        continue
    if MINPORTS and len(pids) < MINPORTS:
        continue
    if LIMIT and made >= LIMIT:
        break
    if ONLYNET and name != ONLYNET:
        continue
    for pid in pids:
        if LIMIT and made >= LIMIT:
            break
        ep = pin_endpoint(pid)
        if ep is None:
            # hidden power pin (GND/VCC/NC) 鈥?Multisim connects by pin name; no label needed
            skipped_hidden += 1
            continue
        if os.environ.get("CONV_REQUIRE_EP") == "1" and ep not in ep_coords:
            # source pin has no endpoint object (dangling in the wire build, e.g. D1/D2 V1.1):
            # creating a connector for it would add a connection the baseline never had
            skipped_noref += 1
            continue
        xy = ep_coords.get(ep)
        if xy is None:
            xy = pin_xy(pid)
        if xy is None:
            print("  no coords for port", pid, "net", name)
            continue
        if ONEPER and name in DONE_NETS:
            continue
        nm = (name + "_" + str(made)) if os.environ.get("CONV_SUFFIXEACH") == "1" else name
        newci, newport = clone_connector(nm, ep, xy[0], xy[1], nodeitem)
        DONE_NETS.add(name)
        CREATED[pid] = newport
        made += 1
print("connectors made", made, "hidden pins skipped", skipped_hidden, "no-endpoint skipped", skipped_noref)

# 3) rebuild CiNodes: template style 鈥?one node per (connector, pin) pair,
#    named after the net (net, net_1, net_2 ...); remove the old big nodes.
for name, pids, nodeitem in ([] if os.environ.get("CONV_NONODE") == "1" else nets):
    k = 0
    for pid in pids:
        npid = CREATED.get(pid)
        if npid is None:
            continue
        nn = copy.deepcopy(nodeitem)
        nodeid = nid()
        nn.set("CiID", nodeid)
        # patch the connector CiPort.Nodes -> new CiNode
        for it2 in container.iter("Item"):
            p2 = it2.find("./CiPort")
            if p2 is not None and it2.get("CiID") == npid:
                nd = p2.find("./Nodes")
                if nd is None:
                    nd = etree.SubElement(p2, "Nodes")
                for x in list(nd):
                    nd.remove(x)
                xe = etree.SubElement(nd, "Item")
                xe.set("CiID", nodeid)
                break
        ne = nn.find("./CiNode")
        ne.set("LocalName", "&ASC" + name + ("" if k == 0 else "_%d" % k))
        ports = ne.find("./Ports")
        if ports is not None:
            for x in list(ports):
                ports.remove(x)
            x1 = etree.SubElement(ports, "Item")
            x1.set("CiID", npid)
            x2 = etree.SubElement(ports, "Item")
            x2.set("CiID", pid)
        container.append(nn)
        k += 1
    nodeitem.getparent().remove(nodeitem)

tree.write(OUT, encoding="utf-8")
print("wrote", OUT)



















