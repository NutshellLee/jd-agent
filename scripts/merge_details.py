
# -*- coding: utf-8 -*-
import json, sys, io, os, re
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import os
from config import ROOT as _R
ROOT = os.path.join(_R, "data")

cards = json.load(open(os.path.join(ROOT, "cards_all.json"), encoding='utf-8'))
details = json.load(open(os.path.join(ROOT, "details_all.json"), encoding='utf-8'))

def norm(t):
    t = (t or "").replace("\r", "\n")
    t = re.sub(r"[\uE000-\uF8FF]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()

REQ = re.compile(r"岗位职责|工作职责|职位描述|任职要求|岗位要求|任职资格|职责描述|工作内容|岗位说明|职责|要求")
merged, dropped = [], Counter()
for c in cards:
    href = c.get("href") or ""
    d = details.get(href) or {}
    jd = norm(d.get("jd") or "")
    title = (c.get("title") or d.get("title") or "").strip()
    company = (c.get("company") or d.get("companyName") or "").strip()
    reason = None
    if not href: reason = "no_href"
    elif not d: reason = "no_detail"
    elif len(jd) < 80: reason = "jd_too_short"
    elif not REQ.search(jd): reason = "no_requirement_section"
    elif not company: reason = "no_company"
    if reason:
        dropped[reason] += 1
        continue
    merged.append({
        "company": company,
        "title": title,
        "keyword": c.get("keyword") or "",
        "area": c.get("area") or "",
        "tags": c.get("tags") or [],
        "addr": norm(d.get("addr") or ""),
        "jd": jd,
        "url": href,
        "source": "nov2026-expand",
    })

out = os.path.join(ROOT, "jd_expand.json")
json.dump(merged, open(out, "w", encoding='utf-8'), ensure_ascii=False, indent=1)
print("cards:", len(cards), "| details:", len(details), "| 保留:", len(merged))
print("剔除:", dict(dropped))
print("公司数:", len(set(x['company'] for x in merged)))
lens = sorted(len(x['jd']) for x in merged)
if lens: print("JD 中位:", lens[len(lens)//2], "| 最短:", lens[0], "| 最长:", lens[-1])
print("输出:", out)
