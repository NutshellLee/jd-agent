#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多智能体最小版：单 Agent 答题 -> 审校 Agent 检查条件 -> 带反馈重答"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = r"D:\Study\projects\jd-agent\scripts"
sys.path.insert(0, HERE)
from agent import run_agent
from llm_backend import generate

CRITIC = """你是审校。用户问题：%s

助理回答：%s

逐条检查回答是否满足问题里提出的每个条件：
1. 问数量的，回答里有没有明确数字
2. 有条件筛选的（关键词、经验、区域、薪资），回答里的每个结果是否真的满足
3. 问「分别是谁」的，是否给出了具体名单

只输出 JSON，不要解释：
{"ok": true 或 false, "unmet": ["未满足的条件，一条一句"]}
如果全部满足，unmet 为空数组。"""

def critic(question, answer):
    raw = generate(CRITIC % (question, (answer or "")[:3000]), temperature=0.1, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return {"ok": True, "unmet": [], "raw": (raw or "")[:200]}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {"ok": True, "unmet": [], "raw": (raw or "")[:200]}

def run_multi(question, verbose=True):
    t0 = time.time()
    a1, tr1 = run_agent(question, verbose=False)
    t1 = time.time()
    v = critic(question, a1)
    t2 = time.time()
    if v.get("unmet"):
        extra = "\n\n上一版回答有以下问题，请逐条修正后重答：\n" + "\n".join("- " + str(x) for x in v["unmet"])
        a2, tr2 = run_agent(question + extra, verbose=False)
    else:
        a2, tr2 = a1, tr1
    t3 = time.time()
    if verbose:
        print("问题：", question)
        print("\n[第一版 %.1fs]\n%s" % (t1 - t0, a1))
        print("\n[审校 %.1fs] ok=%s" % (t2 - t1, v.get("ok")))
        for u in v.get("unmet") or []:
            print("  · 未满足：", u)
        print("\n[第二版 %.1fs]\n%s" % (t3 - t2, a2))
        print("\n总耗时 %.1fs" % (t3 - t0))
    return a2, v

if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？"
    run_multi(q)
