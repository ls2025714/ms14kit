# -*- coding: utf-8 -*-
"""Fig 3-7 动态扫描显示电路的网表断言（配合 report_any.py 产出的 netlist report 用）。

用法:  python verify_fig37.py rep.txt
"""
import sys
from collections import defaultdict

REP = sys.argv[1] if len(sys.argv) > 1 else "rep.txt"
lines = open(REP, encoding="utf-8", errors="replace").read().splitlines()[3:]
nets = defaultdict(list)
pin2net = {}
for l in lines:
    p = l.split()
    if len(p) >= 4:
        nets[p[0]].append(p[2] + "." + p[3])
        pin2net[(p[2], p[3])] = p[0]


def netof(pin):
    for k, v in nets.items():
        if pin in v:
            return k
    return None


# report 的显示名：4 只数码管在报告里写作 U3,U4,U6,U7（与 CiComponent LocalName 有错位）
print("== display row counts ==")
for d in ("U3", "U4", "U6", "U7"):
    print(d, sum(1 for x in sum(nets.values(), []) if x.startswith(d + ".")))

print("== Y -> COM through RP ==")
for y, com in (("U5.Y0", "U3.COM"), ("U5.Y1", "U4.COM"), ("U5.Y2", "U6.COM"), ("U5.Y3", "U7.COM")):
    ny, nc = netof(y), netof(com)
    rp_y = [x for x in nets[ny] if x.startswith("RP")]
    rp_c = [x for x in nets[nc] if x.startswith("RP")]
    same = rp_y and rp_c and rp_y[0].split(".")[0] == rp_c[0].split(".")[0]
    print(("PASS " if same else "FAIL ") + f"{y} -> {com}: {rp_y} / {rp_c}")

print("== segments via R ==")
for seg in "abcdefg":
    ny = netof("U1.O" + seg.upper())
    rs = [x for x in nets[ny] if x.startswith("R") and not x.startswith("RP")]
    rname = rs[0].split(".")[0] if rs else None
    other = [k for k, v in nets.items() if any(x.startswith(rname + ".") for x in v) and k != ny] if rname else []
    cnt = sum(1 for x in nets[other[0]] if x.endswith("." + seg.upper())) if other else 0
    print(("PASS " if cnt == 4 else "FAIL ") + f"U1.O{seg.upper()} -> {seg}: {rname} -> net {other[:1]} count={cnt}")
