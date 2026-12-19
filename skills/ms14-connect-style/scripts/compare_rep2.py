# -*- coding: utf-8 -*-
"""Compare conn_rep2 reports against wire_rep baselines (net group sets, ignore <2 pin nets)."""
import collections
import glob
import os
import re

FIX = r"C:\Users\ASUS\Desktop\play\tasks\鐢靛瓙鎶€鏈疄楠?鏇夸唬鏈琝build_connect\_mf\fix"
REP = os.environ.get("CMP_REP") or os.path.join(FIX, "conn_rep2")
BASE = os.environ.get("CMP_BASE") or os.path.join(FIX, "wire_rep")


def parse(path):
    rows = []
    for line in open(path, encoding="utf-8", errors="replace"):
        if "Netlist Report" in line or line.startswith("---") or line.startswith("Net "):
            continue
        m = re.match(r"^(\S+)\s+(.*?)\s{2,}(\S+)\s+(\S+)\s*$", line.rstrip("\n"))
        if m:
            rows.append((m.group(1), m.group(3) + "." + m.group(4)))
    nets = collections.defaultdict(list)
    for net, cp in rows:
        nets[net].append(cp)
    return nets


def groups(nets):
    return sorted(sorted(v) for v in nets.values() if len(v) >= 2)


ok = True
for rep in sorted(glob.glob(os.path.join(REP, "*.txt"))):
    name = os.path.basename(rep)[:-4]
    base = os.path.join(BASE, name + ".txt")
    if not os.path.exists(base):
        print("NO BASELINE", name)
        continue
    a = parse(rep)
    b = parse(base)
    ga, gb = groups(a), groups(b)
    same = ga == gb
    names_same = set(a) == set(b) or len(a) == len(b)
    print("%-34s nets=%2d/%2d groups=%2d/%2d %s" % (name, len(a), len(b), len(ga), len(gb),
                                                    "OK" if same else "MISMATCH"))
    if not same:
        ok = False
        for x in ga:
            if x not in gb:
                print("    only-new:", x)
        for x in gb:
            if x not in ga:
                print("    only-base:", x)
    elif not names_same or set(a) != set(b):
        print("    (names differ) new=%s base=%s" % (sorted(a), sorted(b)))
print("ALL_OK" if ok else "SOME_MISMATCH")

