# -*- coding: utf-8 -*-
"""第 3 课第 1 步：让现有单 Agent 跑 5 个复杂问题，看它在哪里掉链子"""
import sys, time, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from agent import run_agent

QS = [
 "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？",
 "我做语音的，想转 Agent 岗，简历差什么，深圳哪几家公司最合适？",
 "南山区做 RAG 的公司里，哪些同时要求高并发？",
 "大模型应用岗和经验不限的智能体岗，薪资分布差多少？",
 "要求多智能体的岗位，除了 Agent 还要求什么？",
]
for q in QS:
    t0 = time.time()
    try:
        ans, trace = run_agent(q, verbose=False)
    except Exception as e:
        print("\n=== %s\nERR %s" % (q, e)); continue
    steps = []
    for t in trace:
        if t.get("tool"): steps.append(t["tool"])
        elif t.get("action"): steps.append(t["action"])
    print("\n=== %s" % q)
    print("用时 %.1fs  步骤 %d  %s" % (time.time()-t0, len(trace), "→".join(steps)))
    print("回答：", (ans or "")[:400].replace("\n", " "))
