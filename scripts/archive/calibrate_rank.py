#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""排序校准：抽 40 对简历×岗位，LLM 标相关性，基线 NDCG@10，网格搜权重。

用法: python scripts/calibrate_rank.py --resume "简历.docx"
输出: data/rank_labels.json, data/rank_calibration.json
"""
import argparse, json, math, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT
import numpy as np
from agent import _infer_years, _skills_in, tool_parse_resume
from embedder import encode
from llm_backend import generate
import filter_search as fs
from skills import SKILLS

DATA = os.path.join(ROOT, "data")


def exp_ok(m, years):
    lo, hi = fs.parse_exp_years(m.get("exp"))
    if lo is None:
        return True
    return lo <= years + 1 and years <= hi


def scores(resume, rows):
    years = _infer_years(resume) or 0
    own = set(_skills_in(resume))
    df = {}
    for d in fs.docs:
        t = (d.get("company", "") + " " + d.get("title", "") + " " + (d.get("jd") or "")).lower()
        for s in SKILLS:
            if s.lower() in t:
                df[s] = df.get(s, 0) + 1
    n = len(fs.docs)
    idf = {s: n / max(1, df.get(s, 0)) for s in SKILLS}
    qv = encode([resume[:1500]], is_query=True)[0]
    sem = fs.V @ qv
    out = []
    for m in rows:
        url = m.get("url")
        i = fs.url2idx.get(url) if hasattr(fs, "url2idx") else None
        if i is None:
            i = next((k for k, d in enumerate(fs.docs) if d.get("url") == url), None)
        if i is None:
            continue
        jd_sk = set(_skills_in((m.get("jd") or "") + " " + (m.get("title") or "")))
        if not jd_sk:
            continue
        matched = jd_sk & own
        cov = sum(idf[s] for s in matched) / (sum(idf[s] for s in jd_sk) or 1)
        out.append({"id": url, "company": m.get("company"), "title": m.get("title"),
                    "jd": (m.get("jd") or "")[:700], "cov": cov, "sem": float(sem[i])})
    return out


def label(pair, resume):
    prompt = ("判断岗位与简历的相关性。\n简历摘要：\n" + resume[:1200] +
              "\n\n岗位：" + str(pair["company"]) + " | " + str(pair["title"]) + "\n" +
              str(pair["jd"])[:700] + "\n\n只输出 JSON：{\"rel\": 2 或 1 或 0, \"why\": \"一句话\"}。"
              "2=方向一致且多数要求能对上；1=部分相关；0=不相关。")
    for _ in range(3):
        try:
            raw = generate(prompt, temperature=0.1, no_thinking=True)
            import re
            m = re.search(r'"rel"\s*:\s*([012])', raw)
            if m:
                return int(m.group(1))
        except Exception:
            time.sleep(2)
    return None


def ndcg(order, labels, k=10):
    dcg = 0.0
    for i, idx in enumerate(order[:k]):
        rel = labels.get(idx, 0)
        dcg += (2 ** rel - 1) / math.log2(i + 2)
    ideal = sorted(labels.values(), reverse=True)[:k]
    idcg = sum((2 ** r - 1) / math.log2(i + 2) for i, r in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", required=True)
    ap.add_argument("--n", type=int, default=40)
    a = ap.parse_args()
    r = tool_parse_resume(a.resume)
    if "error" in r:
        print(r["error"]); return
    resume = r["text"]; years = r["years"] or 0
    cand = []
    seen = set()
    for d in fs.docs:
        m = fs.meta_by_url.get(d.get("url"), {})
        if not exp_ok(m, years):
            continue
        cand.append(m)
    print("candidates:", len(cand))
    pairs = scores(resume, cand)
    pairs.sort(key=lambda x: -(0.6 * x["cov"] + 0.3 * x["sem"]))
    top = pairs[:20]
    rest = pairs[20:]
    random.seed(42)
    sample = random.sample(rest, min(20, len(rest)))
    chosen = top + sample
    for p in chosen:
        if p.get("rel") is None:
            p["rel"] = label(p, resume)
        print("labeled:", p["title"], "->", p["rel"], flush=True)
    json.dump({"resume_hash": abs(hash(resume[:200])), "pairs": chosen},
              open(os.path.join(DATA, "rank_labels.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    reuse = os.path.exists(os.path.join(DATA, "rank_labels.json"))
    if reuse:
        try:
            old = json.load(open(os.path.join(DATA, "rank_labels.json"), encoding="utf-8"))
            oldmap = {(x.get("company"), x.get("title")): x.get("rel") for x in old.get("pairs", [])}
            for p in chosen:
                if p["rel"] is None and (p["company"], p["title"]) in oldmap:
                    p["rel"] = oldmap[(p["company"], p["title"])]
        except Exception:
            pass
    labeled = [p for p in chosen if p["rel"] is not None]
    labels = [p["rel"] for p in labeled]
    idx = list(range(len(labeled)))
    base_order = sorted(idx, key=lambda i: -(0.6 * labeled[i]["cov"] + 0.3 * labeled[i]["sem"]))
    base = ndcg(base_order, {i: labeled[i]["rel"] for i in idx})
    print("baseline NDCG@10:", round(base, 3), "| labeled:", len(labeled))
    random.seed(7)
    order = idx[:]; random.shuffle(order)
    k = int(len(order) * 0.6)
    tr, te = order[:k], order[k:]
    sem_vals = [labeled[i]["sem"] for i in idx]
    lo, hi = min(sem_vals), max(sem_vals)
    def norm_sem(i):
        return (labeled[i]["sem"] - lo) / (hi - lo) if hi > lo else 0
    best = None
    for wc in [0.3, 0.4, 0.5, 0.6, 0.7, 0.8]:
        for ws in [0.1, 0.2, 0.3, 0.4, 0.5]:
            s_tr = sorted(tr, key=lambda i: -(wc * labeled[i]["cov"] + ws * norm_sem(i)))
            v = ndcg(s_tr, {i: labels[i] for i in tr})
            if best is None or v > best[0]:
                best = (v, wc, ws)
    v, wc, ws = best
    s_te = sorted(te, key=lambda i: -(wc * labeled[i]["cov"] + ws * norm_sem(i)))
    te_ndcg = ndcg(s_te, {i: labels[i] for i in te})
    out = {"n": len(labeled), "baseline_ndcg10": round(base, 3),
           "best_weights": {"cov": wc, "sem": ws}, "train_ndcg10": round(v, 3),
           "test_ndcg10": round(te_ndcg, 3)}
    print("best:", out)
    json.dump(out, open(os.path.join(DATA, "rank_calibration.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
