#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""50 题完整诊断：逐条判官判定 + 理由 + 归因"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from filter_search import search_filtered
from llm_backend import generate

_q50 = os.path.join(ROOT, "data", "eval_queries_50.json")
if os.path.exists(_q50):
    qs = json.load(open(_q50, encoding="utf-8"))
else:
    src = open(os.path.join(ROOT, "scripts", "eval_filter.py"), encoding="utf-8").read()
    m = re.search(r"QUERIES = \[(.*?)\]", src, re.S)
    qs = re.findall(r'"([^"]+)"', m.group(1))
OUT = os.path.join(ROOT, "data", "eval_diag.json")

def judge(q, ds):
    lines = []
    for i, x in enumerate(ds, 1):
        lines.append("%d. %s | %s | 薪资%s | 经验%s | 学历%s | 地区%s | %s" % (
            i, x.get("company"), x.get("title"), x.get("salary"), x.get("exp"), x.get("edu"),
            x.get("area"), (x.get("jd") or "")[:500].replace("\n", " ")))
    prompt = ("判断以下岗位是否符合查询意图。规则：\n"
              "1) 否定条件（不要求/不要/不接受）判断的是岗位是否满足该条件，对象是岗位要求不是公司属性；\n"
              "2) 岗位未提及某条件时判 false（不算命中，但仍是候选）；仅当岗位文本缺失或无法理解时才填 null；\n"
              "逐行输出 JSON 数组：[{\"id\":1,\"rel\":true或false或null,\"why\":\"不超过12字\"}]\n"
              "查询：" + q + "\n岗位：\n" + "\n".join(lines))
    raw = generate(prompt, temperature=0.0, no_thinking=True)
    mm = re.search(r"\[.*\]", raw or "", re.S)
    if not mm: return []
    try:
        return json.loads(mm.group(0))
    except Exception:
        return []

results, rel_total, total = [], 0, 0
t0 = time.time()
for i, q in enumerate(qs, 1):
    try:
        res, p, sem, n, reasons = search_filtered(q, 5)
    except Exception:
        continue
    ds = [x for _, x in res]
    if not ds: continue
    js = judge(q, ds)
    byid = {d.get("id"): d for d in js if isinstance(d, dict)}
    rel = sum(1 for d in byid.values() if d.get("rel") is True)
    judged = sum(1 for d in byid.values() if d.get("rel") is not None)
    rel_total += rel; total += judged
    results.append({"q": q, "n": n, "items": [{"company": x.get("company"), "title": x.get("title"),
        "area": x.get("area"), "salary": x.get("salary"), "exp": x.get("exp"),
        "rel": (byid.get(k+1) or {}).get("rel"), "why": (byid.get(k+1) or {}).get("why")} for k, x in enumerate(ds)]})
    if i % 10 == 0:
        print("  完成 %d/%d，当前 precision %.3f" % (i, len(qs), rel_total/max(1,total)), flush=True)

json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("完成 %d 题，precision@5 = %.3f（%.0fs）" % (len(results), rel_total/max(1,total), time.time()-t0), flush=True)
from collections import Counter
c = Counter()
for r in results:
    for it in r["items"]:
        if it.get("rel") is False:
            c[it.get("why") or "无理由"] += 1
print("不相关理由 Top 10:", c.most_common(10), flush=True)
