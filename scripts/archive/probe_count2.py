# -*- coding: utf-8 -*-
import sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from agent import run_agent
for q in ["要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？",
          "要求 MCP 且 3-5 年经验的岗位有哪些？"]:
    t0 = time.time()
    ans, tr = run_agent(q, verbose=False)
    print("\nQ:", q, "| %.2fs | %s" % (time.time()-t0, tr[0].get("tool") if tr else "?"))
    print((ans or "")[:420])
