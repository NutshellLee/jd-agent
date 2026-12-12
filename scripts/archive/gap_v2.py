# -*- coding: utf-8 -*-
"""差距 v2：技能按「简历证据强度」算，不按词命中。
强度：2=有负责/上线/量化描述；1=提到；0=无证据
差距 = 1 - Σ(岗位技能权重 × 强度/2)/Σ权重 + 硬条件惩罚
"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
from skills import SKILLS
import agent as A

resume = open(ROOT + r"\data\resume_text.txt", encoding="utf-8").read()
JOBS = json.load(open(ROOT + r"\data\jd_final_new.json", encoding="utf-8"))
years = A._infer_years(resume) or 3.5

SYN = {"ASR": ["语音识别", "语音转写"], "TTS": ["语音合成"], "Agent": ["智能体"],
       "LLM": ["大模型"], "RAG": ["检索增强"], "KWS": ["唤醒"], "CV": ["计算机视觉"],
       "C++": ["c++", "cpp"], "PyTorch": ["pytorch", "torch"], "Docker": ["容器"]}

# 句子切分
sents = [s.strip() for s in re.split(r"[。；\n•·]", resume) if len(s.strip()) >= 4]
STRONG = ("负责", "主导", "上线", "部署", "落地", "调优", "交付", "项目", "客户", "%", "从 ")

def evidence(skill):
    toks = [skill.lower()] + [x.lower() for x in SYN.get(skill, [])]
    hit = [s for s in sents if any(t in s.lower() for t in toks)]
    if not hit:
        return 0, []
    if any(any(w in s for w in STRONG) for s in hit):
        return 2, hit[:2]
    return 1, hit[:2]

# 简历侧证据表
print("== 简历证据（抽样）==")
ev = {}
for s in SKILLS:
    st, hs = evidence(s)
    ev[s] = st
    if st == 2:
        print("  %-12s 强  %s" % (s, (hs[0] if hs else "")[:50]))
print("  强证据技能数:", sum(1 for v in ev.values() if v == 2), "| 弱:", sum(1 for v in ev.values() if v == 1))

# IDF
df = {}
for d in JOBS:
    t = (str(d.get("jd") or "") + " " + str(d.get("title") or "")).lower()
    for s in SKILLS:
        if s.lower() in t: df[s] = df.get(s, 0) + 1
n = len(JOBS)
idf = {s: n / max(1, df.get(s, 0)) for s in SKILLS}

def sal_low(s):
    m = re.match(r"(\d+)-(\d+)K", s or "")
    return int(m.group(1)) if m else None

rows = []
for j in JOBS:
    exp = j.get("exp") or ""
    m = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", exp)
    if m and not (int(m.group(1)) <= years + 1 and years <= int(m.group(2))):
        continue
    t = (str(j.get("jd") or "") + " " + str(j.get("title") or "")).lower()
    req = [s for s in SKILLS if s.lower() in t]
    if not req: continue
    w = sum(idf[s] for s in req) or 1.0
    got = sum(idf[s] * ev[s] / 2 for s in req)
    gap = 1 - got / w
    pen, why = 0.0, []
    if "深圳" not in str(j.get("area") or "") and j.get("area"):
        pen += 0.08; why.append("非深圳")
    sl = sal_low(j.get("salary"))
    if sl is not None and sl < 20: pen += 0.08; why.append("薪资<20K")
    if any(x in str(j.get("title") or "") for x in ("研究", "科学家", "专家", "负责人")):
        pen += 0.10; why.append("研究/专家级")
    rows.append({"company": j.get("company"), "title": j.get("title"), "salary": j.get("salary"),
                 "exp": exp, "area": j.get("area"), "gap": round(gap + pen, 3),
                 "skill_gap": round(gap, 3), "pen": why,
                 "missing": [s for s in req if ev.get(s, 0) == 0][:6],
                 "weak": [s for s in req if ev.get(s, 0) == 1][:6]})
rows.sort(key=lambda x: x["gap"])
clean = [r for r in rows if not r["pen"]]
print("\n== 差距最小的 5 个（硬条件全过）==  共 %d 个候选无惩罚" % len(clean))
for i, r in enumerate(clean[:5], 1):
    print("\n%d. %s | %s | %s | %s" % (i, r["company"], r["title"], r["salary"], r["exp"]))
    print("   差距分 %.3f（技能差距 %.3f）" % (r["gap"], r["skill_gap"]))
    print("   无证据要求:", "、".join(r["missing"]) or "无")
    print("   弱证据要求:", "、".join(r["weak"]) or "无")
