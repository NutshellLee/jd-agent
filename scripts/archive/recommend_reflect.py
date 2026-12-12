#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""推荐反思层：先硬条件校验剔除，再为每条生成推荐理由与缺口。
不改主链路，单独验证。
"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
import agent as A
from llm_backend import generate

resume = open(r"D:\Study\projects\jd-agent\data\resume_text.txt", encoding="utf-8").read()

t0 = time.time()
rec = A.tool_recommend_jobs(resume, top=10)
base_ms = round((time.time() - t0) * 1000)

def years_ok(exp, years):
    m = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", exp or "")
    if not m: return True
    lo, hi = int(m.group(1)), int(m.group(2))
    return lo <= years + 1 and years <= hi

EXCLUDE = ("外包", "驻场", "销售", "讲师", "产品经理", "实习")
years = rec.get("years") or 0
kept, dropped = [], []
for j in rec.get("jobs") or []:
    blob = (j.get("title") or "") + " " + " ".join(j.get("matched") or [])
    if not years_ok(j.get("exp"), years) or any(w in (j.get("title") or "") for w in EXCLUDE):
        dropped.append(j); continue
    kept.append(j)

print("打分推荐 %d 条，硬条件剔除 %d 条，保留 %d 条（%.0fms）" % (len(rec.get("jobs") or []), len(dropped), len(kept), base_ms))
for d in dropped:
    print("  剔除:", d.get("company"), "|", d.get("title"), "|", d.get("exp"))

REASON = """求职者简历要点：%s

岗位：%s｜%s｜%s｜%s
岗位命中的技能：%s
缺失技能：%s

用两句话回答：第一句为什么推荐他，第二句他缺什么。只输出 JSON：{"why": "...", "gap": "..."}
"""

t1 = time.time()
out = []
for j in kept:
    raw = generate(REASON % (resume[:800], j.get("company"), j.get("title"), j.get("salary"), j.get("exp"),
                              "、".join(j.get("matched") or []) or "无", "、".join(j.get("missing") or []) or "无"),
                   temperature=0.2, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    why, gap = "", ""
    if m:
        try:
            d = json.loads(m.group(0)); why, gap = d.get("why", ""), d.get("gap", "")
        except Exception: pass
    out.append({**j, "why": why, "gap": gap})
print("反思生成 %d 条，用时 %.1fs" % (len(out), time.time() - t1))

for i, j in enumerate(out, 1):
    print("\n%d. %s | %s | %s | %s" % (i, j.get("company"), j.get("title"), j.get("salary"), j.get("exp")))
    print("   为什么推：", j["why"])
    print("   缺什么：", j["gap"])
