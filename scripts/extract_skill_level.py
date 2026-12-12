#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""后台预抽：每条 JD 的技能 + 要求程度，写 data/jd_skill_level.json（可续跑）"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from llm_backend import generate

OUT = os.path.join(ROOT, "data", "jd_skill_level.json")
JOBS = [j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))
        if (j.get("jd") or "") and len(j["jd"]) >= 150]
lock = threading.Lock()
store = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}

PROMPT = """从这段招聘 JD 抽取技能要求，每个技能标记要求程度。

JD：
%s

程度只能选：了解 / 熟悉 / 精通 / 负责（主导）
只输出 JSON：{"skills": [{"skill": "技能名，不超过 8 字", "level": "了解|熟悉|精通|负责"}]}

没有明确程度时按：写"了解/基础"→了解；"熟悉/熟练/掌握"→熟悉；"精通/深入"→精通；"负责/主导/架构"→负责。最多 8 个。
"""

todo = [j for j in JOBS if j.get("url") not in store]
print("待抽取:", len(todo), "| 已缓存:", len(store), flush=True)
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
            d = json.loads(m.group(0))
            val = [{"skill": s.get("skill"), "level": s.get("level")} for s in (d.get("skills") or [])
                   if s.get("skill") and s.get("level") in ("了解", "熟悉", "精通", "负责")]
        except Exception:
            val = None
    with lock:
        store[url] = val or []
        done[0] += 1
        if done[0] % 100 == 0:
            json.dump(store, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
            print("  完成 %d/%d，%.0fs" % (done[0], len(todo), time.time() - t0), flush=True)

with ThreadPoolExecutor(max_workers=4) as ex:
    list(ex.map(work, todo))
json.dump(store, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
print("完成：缓存 %d 条，用时 %.0fs" % (len(store), time.time() - t0), flush=True)
