#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端答案评测：跑 agent + 判官打分

用法：
  python scripts/eval_answer.py                  # 40 题全量，串行
  python scripts/eval_answer.py --workers 4      # 4 路并发
  python scripts/eval_answer.py --limit 6
  python scripts/eval_answer.py --ids A01,B01
"""
import argparse, hashlib, json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT
from llm_backend import generate
from agent import run_agent

SET_PATH = os.path.join(ROOT, "data", "eval_answer_set.json")
CACHE_PATH = os.path.join(ROOT, "data", "eval_answer_cache.json")
RESULT_PATH = os.path.join(ROOT, "data", "eval_answer_result.json")


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def judge(meta, item, answer):
    notes = list(meta.get("judge_notes") or [])
    if item.get("judge_note"):
        notes.append(item["judge_note"])
    rubric = meta.get("rubric") or {}
    prompt = (
        "你是严格的评测判官，只根据给出的信息打分，不脑补。\n\n"
        "问题：" + item["question"] + "\n"
        "期望答案：" + item["reference"]["text"] + "\n"
        "判分标准：\n"
        "- correct：" + rubric.get("correct", "") + "\n"
        "- partial：" + rubric.get("partial", "") + "\n"
        "- wrong：" + rubric.get("wrong", "") + "\n"
        "特别说明：" + ("；".join(notes) if notes else "无") + "\n\n"
        "待判答案：\n" + (answer or "")[:2000] + "\n\n"
        '只输出一行 JSON：{"verdict":"correct|partial|wrong","reason":"一句话理由"}'
    )
    last = None
    old_backend = os.environ.get("JD_LLM_BACKEND")
    os.environ["JD_LLM_BACKEND"] = os.environ.get("JD_JUDGE_BACKEND", "api")
    try:
        for _ in range(1):
            try:
                raw = generate(prompt, temperature=0.0)
                m = re.search(r'"verdict"\s*:\s*"(correct|partial|wrong)"', raw)
                if m:
                    r2 = re.search(r'"reason"\s*:\s*"(.*?)"', raw, re.S)
                    return {"verdict": m.group(1), "reason": (r2.group(1) if r2 else "")[:200]}
                m2 = re.search(r"\b(correct|partial|wrong)\b", raw, re.I)
                if m2:
                    return {"verdict": m2.group(1).lower(), "reason": raw[:160]}
                last = RuntimeError('no verdict in output')
            except Exception as e:
                last = e
    finally:
        if old_backend is None:
            os.environ.pop("JD_LLM_BACKEND", None)
        else:
            os.environ["JD_LLM_BACKEND"] = old_backend
    return {"verdict": "unknown", "reason": ("判官调用失败：" + str(last))[:200]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--set", default=SET_PATH)
    ap.add_argument("--result", default=RESULT_PATH)
    ap.add_argument("--cache", default=CACHE_PATH)
    args = ap.parse_args()

    payload = load(args.set, {})
    meta, items = payload.get("meta", {}), payload.get("questions", [])
    if args.ids:
        want = [x.strip() for x in args.ids.split(",") if x.strip()]
        items = [q for q in items if q["id"] in want]
    if args.limit:
        items = items[:args.limit]
    cache = load(args.cache, {})
    prev = load(args.result, [])
    if isinstance(prev, dict):
        prev = prev.get("results", [])
    allres = {r["id"]: r for r in prev if isinstance(r, dict) and r.get("id")}
    lock = threading.Lock()
    counter = {"n": 0}
    total = len(items)

    def save(rec):
        with lock:
            allres[rec["id"]] = rec
            counter["n"] += 1
            json.dump(list(allres.values()), open(args.result, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            print("[%d/%d] %s %s %.0fs %s" % (counter["n"], total, rec["id"], rec["verdict"],
                                              rec["elapsed_s"], rec["question"][:26]), flush=True)

    def run_one(item):
        t0 = time.time()
        try:
            ans, trace = run_agent(item["question"], item.get("resume", ""), [], verbose=False)
        except Exception as e:
            ans = ""
            trace = str(e)
        if not isinstance(ans, str):
            ans = json.dumps(ans, ensure_ascii=False)
        secs = time.time() - t0
        key = item["id"] + "||" + hashlib.sha1((ans or "").encode("utf-8")).hexdigest()[:12]
        with lock:
            verdict = cache.get(key)
        if verdict is None:
            verdict = judge(meta, item, ans)
            if verdict["verdict"] != "unknown":
                with lock:
                    cache[key] = verdict
                    json.dump(cache, open(args.cache, "w", encoding="utf-8"), ensure_ascii=False)
        score = {"correct": 1, "partial": 0.5, "wrong": 0}.get(verdict["verdict"], 0)
        return {"id": item["id"], "category": item.get("category", ""),
                "question": item["question"], "reference": item["reference"]["text"],
                "answer": (ans or "")[:1200], "verdict": verdict["verdict"],
                "score": score, "reason": verdict["reason"], "elapsed_s": round(secs, 1)}

    if args.workers > 1 and total > 1:
        save(run_one(items[0]))
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(run_one, it): it for it in items[1:]}
            for fut in as_completed(futs):
                try:
                    save(fut.result())
                except Exception as e:
                    print("FAIL", futs[fut]["id"], e, flush=True)
    else:
        for it in items:
            save(run_one(it))

    all_list = list(allres.values())
    judged = [r for r in all_list if r["verdict"] != "unknown"]
    total_score = sum(r["score"] for r in judged)
    acc = total_score / len(judged) if judged else 0
    print("\naccuracy = %.3f | 累计 %d 题（判官失败 %d）：%d correct / %d partial / %d wrong" % (
        acc, len(all_list), len(all_list) - len(judged),
        sum(1 for r in all_list if r["verdict"] == "correct"),
        sum(1 for r in all_list if r["verdict"] == "partial"),
        sum(1 for r in all_list if r["verdict"] == "wrong")))
    json.dump({"accuracy": round(acc, 3), "n": len(all_list), "results": all_list},
              open(args.result, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
