# -*- coding: utf-8 -*-
"""排序校准：用 AI 标注的 40 对算 NDCG@10，网格搜索 0.6/0.3 权重是否最优"""
import json, os, sys, itertools
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
ms = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
labels = {r["url"]: r.get("rel") for r in json.load(open(os.path.join(ROOT, "data", "match_labels_ai.json"), encoding="utf-8")) if r.get("rel") is not None}
pool = [j for j in ms["jobs"] if j.get("url") in labels]
print("标注覆盖的候选:", len(pool), "| 标注分布:", {k: sum(1 for v in labels.values() if v == k) for k in (0, 1, 2)})

def ndcg(order, k=10):
    gains = [2 ** (labels[j["url"]] or 0) - 1 for j in order[:k]]
    dcg = sum(g / (1 if i == 0 else __import__("math").log2(i + 1)) for i, g in enumerate(gains))
    ideal = sorted([2 ** (labels[j["url"]] or 0) - 1 for j in pool], reverse=True)[:k]
    idcg = sum(g / (1 if i == 0 else __import__("math").log2(i + 1)) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0

def rank(jobs, wc, ws, wb=1.0):
    return sorted(jobs, key=lambda j: -(wc * j["cov"] + ws * j["sem"] + wb * j["bonus"]))

base = ndcg(rank(pool, 0.6, 0.3))
print("现状权重 0.6 / 0.3: NDCG@10 = %.4f" % base)

best = (base, 0.6, 0.3)
for wc in [x / 20 for x in range(0, 21)]:
    for ws in [x / 20 for x in range(0, 21 - int(wc * 20) + 1)]:
        if wc + ws > 1.0 + 1e-9: continue
        v = ndcg(rank(pool, wc, ws))
        if v > best[0] + 1e-6:
            best = (v, wc, ws)
print("网格最优: wc=%.2f ws=%.2f -> NDCG@10 = %.4f (提升 %+.4f)" % (best[1], best[2], best[0], best[0] - base))

# 前 10 名对照
cur = rank(pool, 0.6, 0.3)[:10]
opt = rank(pool, best[1], best[2])[:10]
for i, (a, b) in enumerate(zip(cur, opt), 1):
    print("%2d | 现状 %-22s %d | 最优 %-22s %d" % (i, (a["title"] or "")[:20], labels[a["url"]], (b["title"] or "")[:20], labels[b["url"]]))
