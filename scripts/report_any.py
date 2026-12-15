import sys
from collections import Counter

from multisim_mcp.multisim_client import MultisimClient

path = sys.argv[1]
outp = sys.argv[2]
c = MultisimClient()
c.connect()
c.open_circuit(path)
c.report_netlist(outp)
txt = open(outp, encoding="utf-8", errors="replace").read()
rows = [l for l in txt.splitlines() if l.strip() and not l.startswith("-")][3:]
nets = Counter(l.split()[0] for l in rows if l.split())
comps = Counter(l.split()[2] for l in rows if len(l.split()) >= 3)
print("top nets:", nets.most_common(12))
print("comps:", comps.most_common(12))
for kw in ("~BI", "~LT", "~EL"):
    hits = [l for l in rows if kw in l]
    print(kw, hits[:3])
