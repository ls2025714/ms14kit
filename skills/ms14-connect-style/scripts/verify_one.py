# -*- coding: utf-8 -*-
"""Open one ms14 in a fresh Multisim session: RunSimulation + report netlist.
Usage: python verify_one.py <file.ms14> <report.txt>"""
import sys
sys.path.insert(0, r"C:\Users\ASUS\Desktop\play\tools\multisim-mcp\.venv\Lib\site-packages")
from multisim_mcp.multisim_client import MultisimClient

f, rep = sys.argv[1], sys.argv[2]
try:
    c = MultisimClient()
    c.connect()
    c.open_circuit(f)
    cir = c.circuit
    cir.RunSimulation(0.3, False)
    st = cir.SimulationState
    err = str(cir.LastErrorMessage or "")[:60]
    try:
        cir.StopSimulation()
    except Exception:
        pass
    try:
        c.report_netlist(rep)
    except Exception as e:
        print("REPORT-EXC", str(e)[:60], flush=True)
    print("STATE=%s ERR=%r REPORT=%s" % (st, err, rep), flush=True)
except Exception as e:
    print("OPEN-EXC", str(e)[:80], flush=True)

