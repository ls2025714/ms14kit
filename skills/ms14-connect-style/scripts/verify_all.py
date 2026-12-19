# -*- coding: utf-8 -*-
"""Verify every file in conn_final2 in a fresh Multisim session and save reports to conn_rep2."""
import os
import subprocess
import sys
import time

BC = r"C:\Users\ASUS\Desktop\play\tasks\鐢靛瓙鎶€鏈疄楠?鏇夸唬鏈琝build_connect"
FIX = os.path.join(BC, "_mf", "fix")
SRC = os.environ.get("VERIFY_SRC") or os.path.join(FIX, "conn_final2")
REP = os.environ.get("VERIFY_REP") or os.path.join(FIX, "conn_rep2")
os.makedirs(REP, exist_ok=True)
PY = r"C:\Users\ASUS\Desktop\play\tools\multisim-mcp\.venv\Scripts\python.exe"
VERIFY = os.path.join(FIX, "verify_one.py")

names = sys.argv[1:] or ["A2_鍗曠骇鏀惧ぇ鐢佃矾", "A3_灏勬瀬璺熼殢鍣?, "A4_宸姩鏀惧ぇ鍣?, "A5_璐熷弽棣堟斁澶х數璺?,
                         "A6_闆嗘垚杩愮畻鏀惧ぇ鍣ㄧ殑搴旂敤", "A7_淇″彿鍙戠敓涓庡姛鏀剧患鍚堢數璺?, "A8_鐩存祦绋冲帇鐢垫簮",
                         "D1_闂ㄧ數璺€昏緫鍔熻兘鍙婃祴璇?, "D2_缁勫悎閫昏緫鐢佃矾", "D3_璇戠爜鍣ㄥ拰鏁版嵁閫夋嫨鍣?,
                         "D4_瑙﹀彂鍣?, "D5_鏃跺簭鐢佃矾娴嬭瘯鍙婄爺绌?, "D6_璁℃暟璇戠爜鏄剧ず鐢佃矾鐨勮璁?,
                         "D7_555鏃跺熀鐢佃矾鐨勫簲鐢?, "D8_鏁板瓧鐢靛瓙绉掕〃"]
env = dict(os.environ)
root = r"C:\Users\ASUS\Desktop\play\tools\multisim-mcp"
env["TEMP"] = os.path.join(root, "tmp")
env["TMP"] = os.path.join(root, "tmp")
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONPATH"] = r"C:\Users\ASUS\Desktop\play\tools\MultisimForge"
for n in names:
    subprocess.run(["taskkill", "/F", "/IM", "multisim.exe"], capture_output=True)
    time.sleep(0.7)
    src = os.path.join(SRC, n + ".ms14")
    rep = os.path.join(REP, n + ".txt")
    if os.path.exists(rep):
        os.remove(rep)
    r = subprocess.run([PY, "-u", VERIFY, src, rep], env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    tail = (r.stdout or "").strip().splitlines()[-1:] or ["<no output>"]
    if r.returncode != 0:
        tail.append("rc=%d %s" % (r.returncode, (r.stderr or "")[-200:]))
    print("%s :: %s" % (n, " ".join(tail)), flush=True)
print("ALLDONE", flush=True)

