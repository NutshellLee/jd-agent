#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""100+ 题双判官评测：跑 agent 一次，两个判官各判一次，输出准确率与一致性 kappa。

用法:
  python scripts/eval_100.py --workers 3
"""
import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time

from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT
from llm_backend import generate
from agent import run_agent

SET_PATH = os.path.join(ROOT, "data", "eval_answer_100.json")
OUT_PATH = os.path.join(ROOT, "data", "eval_answer_100_result.json")
CACHE_PATH = os.path.join(ROOT, "data", "eval_answer_100_cache_v2.json")


def judge(item, answer, model):
    rubric = item.get("rubric") or {}
    note = ("来源判断统一标准：公司名以「某」开头的算匿名来源，匿名来源最多判 partial；"
            "带真实公司名和标题、且至少 3 个相关岗位才算 correct。")
    prompt = (
        note + "\n\n" +
        "你是严格的评测判官，只根据给出的信息打分，不脑补。\n\n"
        "问题：" + item["question"] + "\n"
        "期望答案：" + (item.get("reference") or {}).get("text", "") + "\n"
        "判分标准：\n"
        "- correct：" + rubric.get("correct", "") + "\n"
        "- partial：" + rubric.get("partial", "") + "\n"
        "- wrong：" + rubric.get("wrong", "") + "\n\n"
        "待判答案：\n" + (answer or "")[:1500] + "\n\n"
        '只输出一行 JSON：{"verdict":"correct|partial|wrong","reason":"一句话理由"}'
    )
    for _ in range(3):
        try:
            raw = generate(prompt, temperature=0.1, no_thinking=True, model=model)
            m = re.search(r'"verdict"\s*:\s*"(correct|partial|wrong)"', raw)
            if m:
                r = re.search(r'"reason"\s*:\s*"([^"]*)"', raw)
                return {"verdict": m.group(1), "reason": (r.group(1) if r else "")[:200]}
            m2 = re.search(r"\b(correct|partial|wrong)\b", raw, re.I)
            if m2:
                return {"verdict": m2.group(1).lower(), "reason": raw[:160]}
        except Exception:
            time.sleep(2)
    return {"verdict": "unknown", "reason": "judge failed"}


def cohen_kappa(a, b):
    labels = ["correct", "partial", "wrong"]
    n = len(a)
    if n == 0:
        return 0.0
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pe = 0.0
    for L in labels:
        pa = sum(1 for x in a if x == L) / n
        pb = sum(1 for x in b if x == L) / n
        pe += pa * pb
    return 0.0 if pe >= 1 else (po - pe) / (1 - pe)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--judges", default="deepseek-flash,deepseek-chat")
    ap.add_argument("--out", default=OUT_PATH)
    ap.add_argument("--from-result", default="")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args()
    models = [m.strip() for m in args.judges.split(",") if m.strip()]
    questions = json.load(open(SET_PATH, encoding="utf-8"))["questions"]
    if args.limit:
        questions = questions[:args.limit]
    prev_rows = {}
    if args.from_result and os.path.exists(args.from_result):
        prev = json.load(open(args.from_result, encoding="utf-8"))
        prev_rows = {r["id"]: r for r in prev.get("rows", [])}
    cache = {}
    if os.path.exists(CACHE_PATH):
        try:
            cache = json.load(open(CACHE_PATH, encoding="utf-8"))
        except Exception:
            cache = {}
    lock = threading.Lock()
    rows = []

    def one(item):
        t0 = time.time()
        if item["id"] in prev_rows:
            ans = prev_rows[item["id"]]["answer"]
            trace = []
        else:
            try:
                ans, trace = run_agent(item["question"], item.get("resume", ""), [], verbose=False)
            except Exception as e:
                ans, trace = "", [{"error": str(e)}]
        secs = time.time() - t0
        if not isinstance(ans, str):
            ans = json.dumps(ans, ensure_ascii=False)
        verdicts = {}
        for m in models:
            key = item["id"] + "||" + m + "||" + hashlib.sha1((ans or "").encode("utf-8")).hexdigest()[:12]
            with lock:
                cached = None if args.no_cache else cache.get(key)
            if cached is None:
                cached = judge(item, ans, m)
                with lock:
                    cache[key] = cached
                    json.dump(cache, open(CACHE_PATH, "w", encoding="utf-8"), ensure_ascii=False)
            verdicts[m] = cached
        return {"id": item["id"], "category": item.get("category", ""), "question": item["question"],
                "answer": (ans or "")[:1200], "elapsed_s": round(secs, 1), "verdicts": verdicts}

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(one, q): q for q in questions}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            rows.append(r)
            print("[%d/%d] %s %s %.0fs" % (i, len(questions), r["id"],
                  r["verdicts"][models[0]]["verdict"], r["elapsed_s"]), flush=True)
    rows.sort(key=lambda x: x["id"])
    score = {"correct": 1, "partial": 0.5, "wrong": 0}
    summary = {}
    for m in models:
        vs = [r["verdicts"][m]["verdict"] for r in rows]
        judged = [v for v in vs if v != "unknown"]
        acc = sum(score.get(v, 0) for v in judged) / len(judged) if judged else 0
        summary[m] = {"accuracy": round(acc, 3), "n": len(judged),
                      "correct": vs.count("correct"), "partial": vs.count("partial"),
                      "wrong": vs.count("wrong"), "unknown": vs.count("unknown")}
    if len(models) >= 2:
        a = [r["verdicts"][models[0]]["verdict"] for r in rows]
        b = [r["verdicts"][models[1]]["verdict"] for r in rows]
        both = [(x, y) for x, y in zip(a, b) if x != "unknown" and y != "unknown"]
        summary["agreement"] = {
            "n": len(both),
            "same": sum(1 for x, y in both if x == y),
            "kappa": round(cohen_kappa([x for x, _ in both], [y for _, y in both]), 3),
        }
    out = {"models": models, "n": len(rows), "summary": summary, "rows": rows}
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("SUMMARY", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
