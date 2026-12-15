import re
import sys

OUT = r"C:\Users\ASUS\Desktop\play\tools\multisim-mcp\out"


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


tab = {}
for f in ("seed.ms14.xml", "test.ms14.xml"):
    s = open(OUT + "\\" + f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'(?:Value|String)="([^"]*\.SUBCKT[^"]*)"', s):
        tab.setdefault(norm(m.group(1)), m.group(1))

path = sys.argv[1]
s = open(path, encoding="utf-8", errors="replace").read()
stats = {"hit": 0, "miss": 0}


def repl(m):
    val = m.group(2)
    k = norm(val)
    if k in tab:
        stats["hit"] += 1
        return f'{m.group(1)}="{tab[k]}"'
    stats["miss"] += 1
    return m.group(0)


s2 = re.sub(r'((?:Value|String))="([^"]*\.SUBCKT[^"]*)"', repl, s)
open(path, "w", encoding="utf-8", newline="").write(s2)
print("subckt fix:", stats)
