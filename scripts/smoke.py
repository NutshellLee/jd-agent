#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""smoke：3 条问法固定回归（推荐 / 检索 / 边界）"""
import os, sys
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import intake, agent

intake.reset()
resume = open(r"D:\Study\projects\jd-agent\data\resume_text.txt", encoding="utf-8").read()
CASES = [
    ("推荐最适合我的岗位", resume, {"gap_rank"}, []),
    ("南山区的岗位有哪些", "", {"search_jobs", "strict_count", "gap_rank"}, []),
    ("帮我投一下这个岗位", "", {"boundary", "search_jobs"},
     ["做不了", "不处理", "投递", "边界"]),
]
ok = True
for q, res, tools_ok, kw in CASES:
    try:
        ans, tr = agent.run_agent(q, resume_text=res, verbose=False)
        tool = (tr[0].get("tool") or tr[0].get("action") or "?") if tr else "?"
        a = ans or ""
        pass_tool = tool in tools_ok
        pass_kw = (not kw) or any(k in a for k in kw)
        good = pass_tool and pass_kw
        ok = ok and good
        print("[%s] %s | 工具=%s | 关键词=%s" % ("PASS" if good else "FAIL", q, tool,
              "ok" if pass_kw else "缺"))
        print("    回答:", a[:100].replace("\n", " / "))
    except Exception as e:
        ok = False
        print("[FAIL] %s | 异常: %s" % (q, str(e)[:120]))
print("\n总体:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
