#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""差距最小岗位：完整管线
1) 简历 -> 能力事实（技能+证据+程度）
2) 候选池前 100 -> LLM 抽要求清单（缓存）
3) 集合比对算差距（缺失按 IDF 加权）+ 硬条件惩罚
4) 排序输出前 5 + 缺口 + 报告文件
"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
from llm_backend import generate, stats

CACHE = os.path.join(ROOT, "data", "jd_struct_cache.json")
cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}

resume = open(os.path.join(ROOT, "data", "resume_text.txt"), encoding="utf-8").read()
ms = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
import os as _os
_LIMIT = int(_os.environ.get("LIMIT", "100000"))
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}
_all = [j for j in JOBS.values() if (j.get("jd") or "") and len(j["jd"]) >= 150]
_all.sort(key=lambda j: str(j.get("company") or ""))
cands = _all[:_LIMIT]

def llm_json(prompt, key, temperature=0.0):
    if key in cache:
        return cache[key]
    try:
        raw = generate(prompt, temperature=temperature, no_thinking=True)
    except Exception as e:
        print("  [warn] 调用失败: %s" % str(e)[:80], flush=True)
        return None
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        cache[key] = None
        return None
    try:
        d = json.loads(m.group(0))
        cache[key] = d
        return d
    except Exception:
        cache[key] = None
        return None

# ---------- 1. 简历 -> 能力事实 ----------
print("== 1. 简历抽取 ==", flush=True)
RESUME_PROMPT = """把这段简历抽成能力事实清单。每条必须来自简历原文，不许编造。

简历：
%s

只输出 JSON：
{"facts": [{"skill": "技能名，不超过 8 字", "evidence": "简历原文里的依据，不超过 30 字", "level": "强/中/弱"}]}

强=有项目、量化结果或负责上线；中=用过、有描述；弱=仅列出。最多 40 条。
"""
facts = (llm_json(RESUME_PROMPT % resume[:3000], "resume") or {}).get("facts") or []
print("  事实条数:", len(facts), "| 强:", sum(1 for f in facts if f.get("level") == "强"), flush=True)
for f in facts[:5]:
    print("   ·", f.get("skill"), "|", f.get("level"), "|", (f.get("evidence") or "")[:30], flush=True)

def has_skill(skill, text):
    s = str(skill).lower()
    return s and s in str(text).lower()

def fact_level(req_skill):
    best = 0
    for f in facts:
        if has_skill(f.get("skill"), req_skill) or has_skill(req_skill, f.get("skill")):
            best = max(best, {"强": 1.0, "中": 0.6, "弱": 0.3}.get(f.get("level"), 0.3))
    return best

# ---------- 2. 岗位 -> 要求清单 ----------
JD_PROMPT = """从这段招聘 JD 抽取要求，输出 JSON。

JD：
%s

只输出 JSON：
{"skills": ["必须掌握的技术，每个不超过 8 字，最多 8 个"],
 "years": "经验年限，没有写 不限",
 "type": "应用开发/算法研究/产品/测试/运维/其他",
 "plus": ["加分项，最多 3 个"]}
"""
print("\n== 2. 岗位抽取（候选 %d，已缓存 %d）==" % (len(cands), len(cache)), flush=True)
t0 = time.time()
for i, c in enumerate(cands, 1):
    url = c.get("url")
    if not url or url in cache:
        continue
    jd = (JOBS.get(url) or {}).get("jd") or ""
    if len(jd) < 30:
        cache[url] = None
        continue
    llm_json(JD_PROMPT % jd[:1200], url)
    if i % 10 == 0:
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        print("  已处理 %d/%d，%.0fs" % (i, len(cands), time.time() - t0), flush=True)
json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
ok = sum(1 for c in cands if cache.get(c.get("url")))
print("  抽取成功:", ok, "/", len(cands), flush=True)

# ---------- 3. 差距 ----------
print("\n== 3. 差距计算 ==", flush=True)
from skills import SKILLS
df = {}
for j in JOBS.values():
    t = (str(j.get("jd") or "") + " " + str(j.get("title") or "")).lower()
    for s in SKILLS:
        if s.lower() in t:
            df[s] = df.get(s, 0) + 1
N = len(JOBS)
idf = lambda s: N / max(1, df.get(s, 1))

def sal_low(s):
    m = re.match(r"(\d+)-(\d+)K", s or "")
    return int(m.group(1)) if m else None

rows = []
for c in cands:
    st = cache.get(c.get("url"))
    if not st or not st.get("skills"):
        continue
    req = st["skills"][:8]
    w = sum(idf(s) for s in req) or 1.0
    got = sum(idf(s) * fact_level(s) for s in req)
    gap = 1 - got / w
    pen, why = 0.0, []
    jt = str(st.get("type") or "")
    if jt in ("产品", "测试", "运维"):
        pen += 0.5; why.append(jt + "岗")
    if "深圳" not in str(c.get("area") or "") and c.get("area"):
        pen += 0.1; why.append("非深圳")
    sl = sal_low(c.get("salary"))
    if sl is not None and sl < 20:
        pen += 0.1; why.append("薪资<20K")
    miss = [s for s in req if fact_level(s) == 0]
    rows.append({"company": c.get("company"), "title": c.get("title"), "salary": c.get("salary"),
                 "exp": c.get("exp"), "area": c.get("area"), "type": jt,
                 "gap": round(gap + pen, 3), "pen": why, "missing": miss,
                 "req": req})
rows.sort(key=lambda x: x["gap"])
clean = [r for r in rows if not r["pen"]]

# ---------- 4. 输出 ----------
print("\n== 4. 差距最小的 5 个（无惩罚）== 共 %d 个候选" % len(clean), flush=True)
lines = ["# 差距最小的岗位（2026-12-10）", "",
         "口径：简历抽 %d 条能力事实；候选池 %d 个岗位，抽取要求清单 %d 个；差距 = 1 - 加权能力覆盖 + 硬条件惩罚。"
         % (len(facts), len(cands), ok), ""]
for i, r in enumerate(clean[:5], 1):
    print("\n%d. %s | %s | %s | %s | %s" % (i, r["company"], r["title"], r["salary"], r["exp"], r["type"]), flush=True)
    print("   差距 %.3f | 岗位要求: %s" % (r["gap"], "、".join(r["req"][:6])), flush=True)
    print("   还缺: %s" % ("、".join(r["missing"]) or "无"), flush=True)
    lines += ["## %d. %s | %s" % (i, r["company"], r["title"]), "",
              "- 薪资：%s｜经验：%s｜类型：%s｜地区：%s" % (r["salary"], r["exp"], r["type"], r["area"]),
              "- 差距分：%.3f" % r["gap"],
              "- 岗位要求：%s" % "、".join(r["req"]),
              "- 你还缺：%s" % ("、".join(r["missing"]) or "无"), ""]
open(r"D:\Study\差距最小岗位-20261210.md", "w", encoding="utf-8").write("\n".join(lines))
print("\n调用统计:", stats(), flush=True)
print("报告: D:\\Study\\差距最小岗位-20261210.md", flush=True)
