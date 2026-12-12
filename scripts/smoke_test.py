#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冒烟测试：10 条条件类查询，快速验证过滤"""
import json, os, sys, time, re
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT
from llm_backend import generate
from filter_search import search_filtered

QUERIES = [
    "双休 做多模态的岗位", "50K 以上的 AI 岗位", "不要外包公司的岗位",
    "要求 5 年以上经验的 AI 岗位", "不要求硕士学历的 AI 岗位",
    "福田区的 AI 岗位", "南山科技园的 AI 岗位",
    "要求英语好的 AI 岗位", "要求产品思维的技术岗", "15-30K 的 RAG 岗位 本科",
]

def judge_batch(q, ds):
    lines = []
    for i, m in enumerate(ds, 1):
        lines.append(f"{i}. {m.get('company','')} | {m.get('title','')} | 薪资{m.get('salary','')} | 经验{m.get('exp','')} | 学历{m.get('edu','')} | 地区{m.get('area','')} | {(m.get('jd') or '')[:100]}")
    prompt = ("判断以下岗位是否符合查询意图。每行输出：编号 相关/不相关。\n查询：" + q + "\n\n岗位：\n" + "\n".join(lines) + "\n\n只输出编号和判断。")
    for _ in range(2):
        try:
            out = generate(prompt, temperature=0.1)
            rel = set()
            for line in out.splitlines():
                m = re.match(r"\s*(\d+)\s*[:：]?\s*(.+)", line.strip())
                if m and ("相关" in m.group(2)) and ("不相关" not in m.group(2)):
                    rel.add(int(m.group(1)) - 1)
            return rel
        except Exception:
            pass
    return set()

def run_one(q):
    res, p, sem, n, reasons = search_filtered(q, k=5)
    ds = [m for _, m in res]
    if not ds:
        return q, 0, 0, n
    return q, len(judge_batch(q, ds)), 5, n

t0 = time.time()
results = []
with ThreadPoolExecutor(max_workers=10) as ex:
    futures = {ex.submit(run_one, q): q for q in QUERIES}
    for fut in as_completed(futures, timeout=300):
        try: results.append(fut.result())
        except Exception as e: print("FAIL", e)
rel = sum(r[1] for r in results)
total = sum(r[2] for r in results)
for r in results:
    print(f"{r[1]}/{r[2]} 候选{r[3]} {r[0][:22]}")
print(f"\n冒烟 precision@5: {rel}/{total} = {rel/max(total,1):.3f} 耗时{time.time()-t0:.0f}s")
