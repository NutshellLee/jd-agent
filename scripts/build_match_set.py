# -*- coding: utf-8 -*-
"""生成排序校准的 40 对候选（简历 × 岗位），保存打分分量，供后续网格搜索。"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import numpy as np
import filter_search as fs
from embedder import encode
from skills import SKILLS
import agent as A

resume = open(os.path.join(ROOT, "data", "resume_text.txt"), encoding="utf-8").read()
years = A._infer_years(resume) or 0
own = set(A._skills_in(resume))
print("简历技能数:", len(own), "| 年限:", years)

n = len(fs.docs)
df = {}
for d in fs.docs:
    txt = (d.get("company", "") + " " + d.get("title", "") + " " + (d.get("jd") or "")).lower()
    for s in SKILLS:
        if s.lower() in txt:
            df[s] = df.get(s, 0) + 1
idf = {s: n / max(1, df.get(s, 0)) for s in SKILLS}
qv = encode([resume[:1500]], is_query=True)[0]
sem = fs.V @ qv

rows = []
for i, d in enumerate(fs.docs):
    m = fs.meta_by_url.get(d.get("url"), {})
    lo, hi = fs.parse_exp_years(m.get("exp"))
    if lo is not None and not (lo <= years + 1 and years <= hi):
        continue
    jd_skills = set(A._skills_in((m.get("jd") or "") + " " + (m.get("title") or "")))
    if not jd_skills:
        continue
    matched = jd_skills & own
    denom = sum(idf[s] for s in jd_skills) or 1.0
    cov = sum(idf[s] for s in matched) / denom
    title = str(m.get("title") or "")
    bonus = 0.0
    if any(w in title for w in ("产品经理", "产品负责人", "产品总监", "产品专家")) and "产品经理" not in resume: bonus -= 0.35
    if any(w in title for w in ("讲师", "导师", "培训", "教师", "教练")): bonus -= 0.3
    if "兼职" in title or "实习" in title: bonus -= 0.2
    if any(w in title for w in ("语音", "ASR", "TTS", "算法", "Agent", "智能体", "大模型", "LLM", "RAG", "应用开发")): bonus += 0.1
    score = 0.6 * cov + 0.3 * float(sem[i]) + bonus
    rows.append({"url": m.get("url"), "company": m.get("company"), "title": m.get("title"),
                 "salary": m.get("salary"), "exp": m.get("exp"), "area": m.get("area"),
                 "cov": round(cov, 4), "sem": round(float(sem[i]), 4), "bonus": round(bonus, 2),
                 "score": round(score, 4),
                 "matched": sorted(matched)[:6], "missing": sorted(jd_skills - own)[:4]})
rows.sort(key=lambda x: -x["score"])
top = rows[:40]
json.dump({"resume_skills": sorted(own), "years": years, "jobs": rows}, open(os.path.join(ROOT, "data", "match_set.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("候选:", len(rows), "| 取前 40")

L = ["# 排序校准标注表（2026-12-10）", "",
 "对象：40 对「简历 × 岗位」。目的：人工标 0/1/2，验证现有推荐权重（0.6 技能覆盖 + 0.3 语义 + 角色奖惩）是否合理，再网格搜索调权重。", "",
 "## 打分标准", "",
 "- **2 分**：可投。方向对（Agent/RAG/大模型应用或语音工程），经验落得进去（1-3、3-5、不限），地点深圳，职责与 3.5 年经验匹配。",
 "- **1 分**：部分匹配。方向对但有 1 项硬伤：要 5-10 年、偏算法研究、要 Java/Go 主导、专家/架构师级、外地。",
 "- **0 分**：不匹配。方向不符（纯视觉、纯语音算法研究、产品、销售、讲师、外包驻场）、经验差 5 年以上、实习/应届。",
 "",
 "## 标注表（先标前 10 对，记下用时）", "",
 "| # | 公司 | 岗位 | 薪资 | 经验 | 地区 | 命中技能 | 缺失技能 | 打分 |", "|---|---|---|---|---|---|---|---|---|"]
for i, j in enumerate(top, 1):
    L.append("| %d | %s | %s | %s | %s | %s | %s | %s |  |" % (
        i, (j.get("company") or "")[:14], (j.get("title") or "")[:26], j.get("salary") or "面议",
        j.get("exp") or "—", j.get("area") or "—", "、".join(j["matched"][:4]), "、".join(j["missing"][:3])))
L += ["", "标注完把用时告诉我：从第 1 对到第 10 对花了多少分钟。"]
out = r"D:\Study\匹配度标注表-20261210.md"
open(out, "w", encoding="utf-8").write("\n".join(L))
print("written", out)
