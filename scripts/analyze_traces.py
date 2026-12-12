#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分析 traces.jsonl：耗时分布、慢查询、步数统计"""
import json, os, sys, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
from config import ROOT

path = os.path.join(ROOT, "data", "traces.jsonl")
if not os.path.exists(path):
    print("没有 traces.jsonl，先跑几次问答")
    sys.exit(0)

recs = []
for line in open(path, encoding="utf-8"):
    line = line.strip()
    if line:
        try: recs.append(json.loads(line))
        except: pass

print(f"记录数: {len(recs)}")
if not recs: sys.exit(0)

times = [r.get("elapsed_ms", 0) for r in recs]
steps = [len(r.get("trace", [])) for r in recs]
print(f"耗时: 中位 {statistics.median(times)/1000:.1f}s | 平均 {statistics.mean(times)/1000:.1f}s | 最慢 {max(times)/1000:.1f}s")
print(f"步数: 中位 {statistics.median(steps)} | 最多 {max(steps)}")
print(f"缓存命中: {sum(1 for r in recs if r.get('cached'))}")

print("\n=== 最慢的 5 条 ===")
for r in sorted(recs, key=lambda x: -x.get("elapsed_ms", 0))[:5]:
    q = r.get("question", "")[:40]
    print(f"{r.get('elapsed_ms',0)/1000:.1f}s [{len(r.get('trace',[]))} 步] {q}")

print("\n=== 步数最多的 5 条 ===")
for r in sorted(recs, key=lambda x: -len(x.get("trace", [])))[:5]:
    q = r.get("question", "")[:40]
    tools = " -> ".join(t.get("tool") or t.get("action", "?") for t in r.get("trace", []))
    print(f"{len(r.get('trace',[]))} 步 {q} | {tools}")
