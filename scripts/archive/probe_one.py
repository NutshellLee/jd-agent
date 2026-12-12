# -*- coding: utf-8 -*-
import sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from agent import run_agent
q = "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？"
t0 = time.time()
ans, trace = run_agent(q, verbose=False)
print("用时 %.1fs，步骤数 %d" % (time.time()-t0, len(trace)))
for t in trace:
    print("  step", t.get("step"), "|", t.get("tool") or t.get("action") or "", "|", str(t.get("note") or "")[:60])
print("\n回答：\n", ans)
