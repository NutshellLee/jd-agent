# -*- coding: utf-8 -*-
import sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from agent import run_agent, tool_market_stats
out = tool_market_stats(keyword="MCP", filters={"exp": "3-5年"})
print("tool_market_stats 直接调：count =", out.get("count"), "total =", out.get("total"))
for q in ["要求 MCP 且 3-5 年经验的岗位有多少家？"]:
    t0 = time.time()
    ans, tr = run_agent(q, verbose=False)
    print("\nQ:", q, "| %.1fs | steps %d" % (time.time()-t0, len(tr)))
    for s in tr: print("   ", s.get("tool"), "|", str(s.get("note") or "")[:40])
    print("A:", (ans or "")[:300].replace("\n"," "))
