import sys
import time

from multisim_mcp.multisim_client import MultisimClient

c = MultisimClient()
c.connect()
c.open_circuit(sys.argv[1])
cir = c.circuit
try:
    cir.RunSimulation(0.5, False)
    s = []
    for _ in range(8):
        time.sleep(0.3)
        s.append(int(cir.SimulationState))
    print("states:", s)
except Exception as e:
    print("err", repr(e)[:200])
