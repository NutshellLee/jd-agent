#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""软性查询评测：当前链路取前 pool 个，判官判相关性，算 precision@5 / recall@5 / hit@5。

precision@5 的分母固定为 5，语料里相关岗位少于 5 个时天花板很低，不能单独看；
recall@5 = top5 命中数 / 前 pool 个里的相关总数，才是公平的召回指标。
"""
import argparse, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT
from llm_backend import generate
import filter_search


def judge(q, jobs):
    lines = []
    for i, m in enumerate(jobs, 1):
        lines.append(f"{i}. {m.get('company','')} | {m.get('title','')} | {(m.get('jd') or '')[:180]}")
    prompt = ("判断以下岗位是否符合求职者的查询意图。每个岗位输出一行：编号 相关/不相关。\n查询：" + q
              + "\n\n岗位列表：\n" + "\n".join(lines) + "\n\n只输出编号和判断，不要解释。")
    for _ in range(3):
        try:
            out = generate(prompt, temperature=0.1)
            rel = set()
            for line in out.splitlines():
                mm = re.match(r"\s*(\d+)\s*[:：]?\s*(.+)", line.strip())
                if mm and "相关" in mm.group(2) and "不相关" not in mm.group(2):
                    rel.add(int(mm.group(1)) - 1)
            return rel
        except Exception:
            time.sleep(2)
    return set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default=os.path.join(ROOT, "data", "eval_soft_set.json"))
    ap.add_argument("--result", default=os.path.join(ROOT, "data", "eval_soft_result.json"))
    ap.add_argument("--label", default="baseline")
    ap.add_argument("--pool", type=int, default=20)
    ap.add_argument("--topk", type=int, default=5)
    args = ap.parse_args()
    items = json.load(open(args.set, encoding="utf-8"))
    rows = []
    sum_p = sum_r = hits5 = judged_queries = 0.0
    t0 = time.time()
    for it in items:
        q = it["query"]
        res, p, sem, n, reasons = filter_search.search_filtered(q, args.pool)
        jobs = [m for _, m in res[:args.pool]]
        rel = judge(q, jobs) if jobs else set()
        top5 = set(range(min(args.topk, len(jobs))))
        rel_top5 = rel & top5
        rel_pool = len(rel)
        prec = len(rel_top5) / max(1, min(args.topk, len(jobs))) if jobs else 0.0
        rec = (len(rel_top5) / rel_pool) if rel_pool else (0.0 if jobs else 0.0)
        hit = 1.0 if rel_top5 else 0.0
        sum_p += prec
        sum_r += rec
        hits5 += hit
        judged_queries += 1
        rows.append({"id": it["id"], "query": q, "n": len(jobs), "relevant_pool": rel_pool,
                     "relevant_top5": len(rel_top5), "precision5": round(prec, 3),
                     "recall5": round(rec, 3), "hit5": hit,
                     "jobs": [{"company": j.get("company"), "title": j.get("title"),
                               "relevant": i in rel} for i, j in enumerate(jobs)]})
        print("%s rel=%d pool_rel=%d recall5=%.2f prec5=%.2f %s" % (
            it["id"], len(rel_top5), rel_pool, rec, prec, q), flush=True)
    out = {"label": args.label, "set": os.path.basename(args.set), "n_queries": judged_queries,
           "pool": args.pool, "topk": args.topk,
           "mean_precision5": round(sum_p / judged_queries, 3) if judged_queries else 0,
           "mean_recall5": round(sum_r / judged_queries, 3) if judged_queries else 0,
           "hit_rate5": round(hits5 / judged_queries, 3) if judged_queries else 0,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(args.result, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("MEAN precision@5=%.3f recall@5=%.3f hit@5=%.3f" % (
        out["mean_precision5"], out["mean_recall5"], out["hit_rate5"]))


if __name__ == "__main__":
    main()
