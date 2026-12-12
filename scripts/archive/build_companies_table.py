# -*- coding: utf-8 -*-
# 组装公司表：融资阶段、规模、行业、公司介绍 + 该公司在库里的岗位数与薪资区间。
# 用法：python scripts/build_companies_table.py
import json, os, re
from collections import Counter

ROOT = r"D:\Study\projects\jd-agent"
DATA = os.path.join(ROOT, "data")

jobs = json.load(open(os.path.join(DATA, "jd_final_new.json"), encoding="utf-8"))
comp = json.load(open(os.path.join(DATA, "companies.json"), encoding="utf-8")) if os.path.exists(os.path.join(DATA, "companies.json")) else {}

def base_k(s):
    m = re.match(r"(\d+)(?:-(\d+))?K", str(s or ""))
    return int(m.group(1)) if m else None

# 公司名 -> 记录；companies.json 的名字可能是截断的，用 jd 里的原始公司名做键
by_name = {}
for c in comp.values():
    nm = (c.get("name") or "").strip()
    if nm:
        by_name[nm] = c

table = {}
for j in jobs:
    nm = (j.get("company") or "").strip()
    if not nm:
        continue
    rec = table.setdefault(nm, {"name": nm, "jobCount": 0, "salaries": [], "keywords": Counter(), "titles": []})
    rec["jobCount"] += 1
    k = base_k(j.get("salary"))
    if k is not None:
        rec["salaries"].append(k)
    if j.get("keyword"):
        rec["keywords"][j["keyword"]] += 1
    rec["titles"].append(j.get("title") or "")

out = []
for nm, r in table.items():
    c = by_name.get(nm, {})
    sal = sorted(r["salaries"])
    out.append({
        "name": nm,
        "financing": c.get("financing", ""),
        "size": c.get("size", ""),
        "industry": c.get("industry", ""),
        "intro": c.get("intro", ""),
        "url": c.get("url", ""),
        "jobCount": r["jobCount"],
        "salaryMin": sal[0] if sal else None,
        "salaryMax": sal[-1] if sal else None,
        "topKeywords": [k for k, _ in r["keywords"].most_common(3)],
        "titles": r["titles"][:5],
    })
out.sort(key=lambda x: -x["jobCount"])
json.dump(out, open(os.path.join(DATA, "companies_final.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

with_info = sum(1 for x in out if x["financing"] or x["size"] or x["industry"])
with_intro = sum(1 for x in out if x["intro"])
print(f"公司 {len(out)} 家 | 有规模/融资/行业 {with_info} | 有介绍 {with_intro} | 岗位 {len(jobs)}")
