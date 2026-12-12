#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并发抽取全库 JD 要求 -> data/jd_struct_cache.json（与 gap_pipeline 共用缓存）"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
from llm_backend import generate

CACHE = os.path.join(ROOT, "data", "jd_struct_cache.json")
lock = threading.Lock()
cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
JOBS = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))

PROMPT = """从这段招聘 JD 抽取要求，输出 JSON。

JD：
%s

只输出 JSON：
{"skills": ["必须掌握的技术，每个不超过 8 字，最多 8 个"],
 "years": "经验年限，没有写 不限",
 "type": "应用开发/算法研究/产品/测试/运维/其他",
 "plus": ["加分项，最多 3 个"]}
"""

todo = [j for j in JOBS if (j.get("jd") or "") and len(j["jd"]) >= 150 and j.get("url") not in cache]
print("待抽取:", len(todo), "| 已缓存:", len(cache), flush=True)
done = [0]
t0 = time.time()

def work(j):
    url = j.get("url")
    try:
        raw = generate(PROMPT % j["jd"][:1200], temperature=0.0, no_thinking=True)
    except Exception:
        return
    m = re.search(r"\{.*\}", raw or "", re.S)
    val = None
    if m:
        try:
            val = json.loads(m.group(0))
        except Exception:
            val = None
    with lock:
        cache[url] = val
        done[0] += 1
        if done[0] % 50 == 0:
            json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
            print("  完成 %d/%d，%.0fs" % (done[0], len(todo), time.time() - t0), flush=True)

with ThreadPoolExecutor(max_workers=4) as ex:
    list(ex.map(work, todo))
json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
ok = sum(1 for v in cache.values() if v)
print("全部完成: 缓存 %d 条，有效 %d 条，用时 %.0fs" % (len(cache), ok, time.time() - t0), flush=True)
