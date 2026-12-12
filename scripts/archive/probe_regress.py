# -*- coding: utf-8 -*-
import sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from agent import run_agent
for q in ["南山区有哪些岗位", "要求博士的岗位有哪些", "有哪些大厂的 AI 岗位", "做语音的岗位有哪些"]:
    t0 = time.time()
    try:
        ans, tr = run_agent(q, verbose=False)
        print("%-20s %.2fs %-12s %s" % (q, time.time()-t0, tr[0].get("tool") or "?", (ans or "")[:70].replace("\n"," ")))
    except Exception as e:
        print(q, "ERR", e)
