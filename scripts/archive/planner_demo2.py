#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""计划器 v2：计划器只选能力，参数由代码解析。验证 3 道复杂题。"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = r"D:\Study\projects\jd-agent\scripts"
sys.path.insert(0, HERE)
import agent as A
from llm_backend import generate

JOBS = json.load(open(r"D:\Study\projects\jd-agent\data\jd_final_new.json", encoding="utf-8"))
AREAS = ["南山区", "福田区", "宝安区", "龙岗区", "罗湖区", "龙华区", "坪山区", "盐田区", "光明区", "深圳"]

def parse(q):
    must, exp = A._strict_constraints(q)
    area = next((a for a in AREAS if a in q), None)
    sal = None
    m = re.search(r"(\d+)\s*K\s*以上", q) or re.search(r"(\d+)\s*K", q)
    if m:
        sal = int(m.group(1))
    uniq_company = ("公司" in q) or ("家" in q)
    return {"must": must, "exp": exp, "area": area, "salary_min": sal, "uniq_company": uniq_company}

def filt(j, c):
    txt = ((j.get("jd") or "") + " " + (j.get("title") or "")).lower()
    if c["must"] and not any(w.lower() in txt for w in c["must"]):
        return False
    if c["exp"]:
        mm = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", j.get("exp") or "")
        if not mm or not (int(mm.group(1)) <= c["exp"][0] and c["exp"][1] <= int(mm.group(2))):
            return False
    if c["area"] and c["area"] not in str(j.get("area") or ""):
        return False
    if c["salary_min"]:
        mm = re.match(r"(\d+)-(\d+)K", j.get("salary") or "")
        if not mm or int(mm.group(1)) < c["salary_min"]:
            return False
    return True

CAPS = {
 "count": "数出满足条件的岗位数（或公司数），问法含「有几家/多少家/多少个」",
 "list":  "列出满足条件的岗位名单，问法含「有哪些/分别是谁」",
 "search": "按语义检索相近岗位，没有硬条件时用",
}

PLAN_PROMPT = """你是规划器。根据问题选一个能力，只输出 JSON。

能力：
- count：数满足硬条件的岗位数或公司数
- list：列出满足硬条件的岗位名单
- search：语义检索相近岗位

输出：{"capability": "count|list|search", "reason": "一句话"}

问题：%s
"""

def plan(q):
    raw = generate(PLAN_PROMPT % q, temperature=0.0, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        return d if d.get("capability") in CAPS else None
    except Exception:
        return None

def execute(q, cap):
    t0 = time.time()
    c = parse(q)
    if cap == "search" or not (c["must"] or c["exp"] or c["area"] or c["salary_min"]):
        r = A.tool_search_jobs(q, 5)
        return {"cap": "search", "jobs": r.get("jobs", [])[:5], "ms": round((time.time()-t0)*1000)}, c
    hits = [j for j in JOBS if filt(j, c)]
    if c["uniq_company"]:
        seen, uniq = set(), []
        for j in hits:
            k = j.get("company")
            if k in seen: continue
            seen.add(k); uniq.append(j)
        hits = uniq
    return {"cap": cap, "count": len(hits), "sample": [
        {"company": j.get("company"), "title": j.get("title"), "salary": j.get("salary"),
         "exp": j.get("exp"), "area": j.get("area")} for j in hits[:5]],
        "ms": round((time.time()-t0)*1000)}, c

def render(q, res, c):
    cond = []
    if c["must"]: cond.append("、".join(c["must"]))
    if c["exp"]: cond.append("经验 %d-%d 年" % c["exp"])
    if c["area"]: cond.append(c["area"])
    if c["salary_min"]: cond.append("薪资 %dK 以上" % c["salary_min"])
    head = ("共 %d %s满足条件（%s）" % (res["count"], "家公司" if c["uniq_company"] else "个岗位", "、".join(cond))) if res["cap"] != "search" else "语义检索结果："
    lines = [head]
    for j in res.get("sample") or res.get("jobs") or []:
        lines.append("- %s | %s | %s | %s | %s" % (j.get("company"), j.get("title"), j.get("salary"), j.get("exp"), j.get("area")))
    return "\n".join(lines)

QS = [
 "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？",
 "南山区的 RAG 岗位、要求 3-5 年、薪资 25K 以上，有哪些？",
 "公司同时做语音和智能体的岗位有多少家，都在哪个区？",
]
for q in QS:
    t0 = time.time()
    p = plan(q)
    print("\n" + "=" * 56)
    print("Q:", q)
    print("计划:", json.dumps(p, ensure_ascii=False) if p else "无")
    if not p:
        print("回退"); continue
    res, c = execute(q, p["capability"])
    print("解析条件:", c)
    print("结果:", json.dumps(res, ensure_ascii=False)[:220])
    print("作答:\n" + render(q, res, c))
    print("用时 %.1fs" % (time.time() - t0))
