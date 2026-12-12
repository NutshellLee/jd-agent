#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""计划器原型：复杂问题先拆计划 -> 逐步调工具 -> 汇总作答。
不接主链路，只做验证。
"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = r"D:\Study\projects\jd-agent\scripts"
sys.path.insert(0, HERE)
import agent as A
from llm_backend import generate

TOOLS = {
    "search_jobs": A.tool_search_jobs,
    "market_stats": A.tool_market_stats,
}

PLAN_PROMPT = """你是任务规划器。把用户问题拆成 1 到 3 个可执行步骤。

可用工具：
- search_jobs(query, k)：按语义检索岗位，返回岗位列表
- market_stats(field="all", keyword=None, keywords=None, filters=None)：全库统计，keyword 是单个关键词命中数，filters 支持 edu/exp/area/salary_min

只输出 JSON：
{"steps": [{"goal": "这一步要拿到什么", "tool": "工具名", "args": {"参数": "值"}}]}

问题：%s
"""

ANSWER_PROMPT = """根据工具结果回答问题。只依据结果，不要编造。

问题：%s

各步骤结果：
%s

要求：直接回答，涉及数量和名单时必须与结果一致；结果不足就说明缺什么。
"""

def needs_plan(q):
    cond = len(re.findall(r"(且|并且|同时|、)", q))
    sub = q.count("？") + q.count("?")
    return cond >= 1 or sub >= 2 or ("分别" in q and "有几家" in q)

def make_plan(q):
    raw = generate(PLAN_PROMPT % q, temperature=0.0, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        steps = d.get("steps") or []
        if not steps or len(steps) > 3:
            return None
        for s in steps:
            if s.get("tool") not in TOOLS:
                return None
        return steps
    except Exception:
        return None

def run_plan(steps):
    out = []
    for i, s in enumerate(steps, 1):
        t0 = time.time()
        try:
            res = TOOLS[s["tool"]](**(s.get("args") or {}))
            ok = True
        except Exception as e:
            res, ok = {"error": str(e)}, False
        out.append({"step": i, "goal": s.get("goal"), "tool": s["tool"],
                    "ms": round((time.time() - t0) * 1000), "ok": ok, "result": res})
    return out

def answer(q, results):
    brief = []
    for r in results:
        res = r["result"]
        if isinstance(res, dict) and "jobs" in res:
            jobs = res["jobs"][:6]
            brief.append("步骤%d（%s）：候选 %s 条，前几条：%s" % (
                r["step"], r["goal"], res.get("candidates", len(jobs)),
                "; ".join("%s|%s|%s|%s" % (j.get("company"), j.get("title"), j.get("salary"), j.get("exp")) for j in jobs)))
        else:
            brief.append("步骤%d（%s）：%s" % (r["step"], r["goal"], json.dumps(res, ensure_ascii=False)[:400]))
    return generate(ANSWER_PROMPT % (q, "\n".join(brief)), temperature=0.2, no_thinking=True), brief

QS = [
 "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？",
 "南山区的 RAG 岗位、要求 3-5 年、薪资 25K 以上，有哪些？",
 "公司同时做语音和智能体的岗位有多少家，都在哪个区？",
]
for q in QS:
    print("\n" + "=" * 60)
    print("问题:", q, "| 需要计划:", needs_plan(q))
    t0 = time.time()
    steps = make_plan(q)
    print("计划:", json.dumps(steps, ensure_ascii=False)[:300] if steps else "无")
    if not steps:
        print("回退旧路径")
        continue
    res = run_plan(steps)
    for r in res:
        print("  步骤%d %s -> %sms ok=%s" % (r["step"], r["tool"], r["ms"], r["ok"]))
    ans, brief = answer(q, res)
    print("答案:", ans[:400].replace("\n", " "))
    print("用时 %.1fs" % (time.time() - t0))
