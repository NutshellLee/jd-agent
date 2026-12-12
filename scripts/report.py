#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地统计报告：读 traces.jsonl 和评测结果，打印延迟、准确率、一致性。

用法:
  python scripts/report.py            # 全部
  python scripts/report.py --days 7   # 最近 7 天
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT
from datetime import datetime, timedelta, timezone

DATA = os.path.join(ROOT, "data")


def pct(values, p):
    if not values:
        return 0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round(p / 100 * len(s))) - 1))
    return s[idx]


def load_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return None


def traces_section(days):
    path = os.path.join(DATA, "traces.jsonl")
    if not os.path.exists(path):
        print("提问记录：暂无 traces.jsonl")
        return
    cutoff = None
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = []
    n_bad = 0
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            n_bad += 1
            continue
        ts = rec.get("ts")
        if cutoff and ts:
            try:
                t = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone(timedelta(hours=8)))
                ts_utc = t.astimezone(timezone.utc)
                if ts_utc < cutoff:
                    continue
            except Exception:
                pass
        rows.append(rec.get("elapsed_ms") or 0)
    if not rows:
        print("提问记录：范围内没有数据")
        return
    print("提问记录：%d 次" % len(rows))
    print("  延迟  P50 %5.2f s | P90 %5.2f s | 最大 %5.2f s" % (
        pct(rows, 50) / 1000, pct(rows, 90) / 1000, max(rows) / 1000))
    if n_bad:
        print("  跳过无法解析的行：%d" % n_bad)


def eval_section():
    specs = [
        ("四功能 20 题", "eval_answer_functions_after_area.json", "accuracy"),
        ("开发集 40", "eval_answer_regress_dev2.json", "accuracy"),
        ("留出集 30", "eval_answer_regress_holdout2.json", "accuracy"),
        ("120 题双判官", "eval_answer_100_result_v2.json", "double"),
        ("软性 GT 30", "eval_soft_gt_result7.json", "soft"),
    ]
    print("\n评测结果（取最新文件）：")
    for name, fname, kind in specs:
        d = load_json(os.path.join(DATA, fname))
        if not d:
            print("  %-14s 未找到 %s" % (name, fname))
            continue
        if kind == "double" and "summary" in d:
            s = d["summary"]
            models = d.get("models") or []
            accs = " / ".join(str(s[m]["accuracy"]) for m in models)
            k = (s.get("agreement") or {}).get("kappa")
            print("  %-14s 准确率 %s | kappa %s" % (name, accs, k))
        elif kind == "soft":
            print("  %-14s precision@5 %s | coverage %s" % (name, d.get("mean_precision"), d.get("mean_coverage")))
        else:
            arr = d.get("results") or d
            judged = [r for r in arr if isinstance(r, dict) and r.get("verdict") != "unknown"]
            if not judged:
                print("  %-14s 无有效数据" % name)
                continue
            score = sum({"correct": 1, "partial": 0.5}.get(r.get("verdict"), 0) for r in judged)
            times = sorted(r.get("elapsed_s") or 0 for r in judged)
            print("  %-14s 准确率 %.3f | P90 %.1f s" % (name, score / len(judged), pct(times, 90)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0)
    args = ap.parse_args()
    from ui import print_logo
    print_logo()
    traces_section(args.days)
    eval_section()


if __name__ == "__main__":
    main()
