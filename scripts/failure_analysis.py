#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""失败案例分类：基于 judge_cache 统计每条查询命中，按失败类型归类"""
import json, os, sys
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
from config import ROOT

cache_path = os.path.join(ROOT, "data", "judge_cache.json")
if not os.path.exists(cache_path):
    print("没有 judge_cache.json")
    sys.exit(0)
cache = json.load(open(cache_path, encoding="utf-8"))
by_q = defaultdict(lambda: [0, 0])
for k, v in cache.items():
    q = k.split("||")[0]
    by_q[q][1] += 1
    if v:
        by_q[q][0] += 1

print(f"缓存记录 {len(cache)} 条，查询 {len(by_q)} 个")
print()
buckets = {"0 命中": [], "1-2 命中": [], "3-5 命中": []}
for q, (hit, total) in by_q.items():
    ratio = hit / total if total else 0
    if hit == 0:
        buckets["0 命中"].append(q)
    elif hit <= 2:
        buckets["1-2 命中"].append(q)
    else:
        buckets["3-5 命中"].append(q)

for name, qs in buckets.items():
    print(f"=== {name} ({len(qs)}) ===")
    for q in qs:
        hit, total = by_q[q]
        print(f"  {hit}/{total} {q}")
    print()
