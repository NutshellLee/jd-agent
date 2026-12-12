#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""压测：对 /ask 打并发，报 QPS 与分位时延。"""
import argparse, json, sys, time, statistics, threading
from concurrent.futures import ThreadPoolExecutor
import requests

RULE_QS = ["有哪些要求博士的岗位", "南山区有哪些岗位", "要求硕士的岗位有哪些",
           "深圳有哪些 AI 岗位", "3-5 年经验的岗位有多少", "本科的岗位有哪些",
           "有哪些大厂的 AI 岗位"]
CACHE_QS = ["有哪些要求博士的岗位"]
MIX_QS = RULE_QS + ["做 RAG 的岗位需要什么经验", "多模态算法岗位要什么背景"]


def run(url, questions, total, workers, timeout=180):
    results, lock, idx = [], threading.Lock(), [0]

    def worker():
        s = requests.Session()
        while True:
            with lock:
                i = idx[0]
                idx[0] += 1
            if i >= total:
                return
            q = questions[i % len(questions)]
            t0 = time.time()
            rec = {"q": q, "dt": round(time.time() - t0, 3)}
            try:
                r = s.post(url + "/ask", json={"question": q}, timeout=timeout)
                rec["dt"] = round(time.time() - t0, 3)
                rec["ok"] = r.status_code == 200
                if r.status_code == 200:
                    j = r.json()
                    rec["cached"] = j.get("cached")
                    rec["degraded"] = j.get("degraded")
                    rec["chars"] = len(j.get("answer") or "")
            except Exception as e:
                rec["dt"] = round(time.time() - t0, 3)
                rec["ok"] = False
                rec["err"] = str(e)[:120]
            with lock:
                results.append(rec)

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for _ in range(workers):
            ex.submit(worker)
    wall = time.time() - t0
    ds = sorted(r["dt"] for r in results)
    ok = [r for r in results if r.get("ok")]
    slow = sorted(results, key=lambda r: -r["dt"])[:5]
    pct = lambda p: round(ds[min(len(ds) - 1, int(round((len(ds) - 1) * p)))], 3) if ds else None
    summary = {
        "total": len(results), "ok": len(ok), "errors": len(results) - len(ok),
        "workers": workers, "wall_s": round(wall, 2),
        "qps": round(len(results) / wall, 2),
        "p50": pct(0.5), "p95": pct(0.95), "p99": pct(0.99), "max": round(max(ds), 3) if ds else None,
        "cache_hits": sum(1 for r in results if r.get("cached")),
        "degraded": sum(1 for r in results if r.get("degraded")),
        "slowest": slow,
    }
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8010")
    ap.add_argument("--mode", default="rule", choices=["rule", "cache", "mixed"])
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--total", type=int, default=200)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    qs = {"rule": RULE_QS, "cache": CACHE_QS, "mixed": MIX_QS}[a.mode]
    s = run(a.url, qs, a.total, a.workers)
    s["mode"] = a.mode
    print(json.dumps(s, ensure_ascii=False, indent=1))
    if a.out:
        json.dump(s, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
