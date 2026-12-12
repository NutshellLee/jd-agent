# -*- coding: utf-8 -*-
import json, os, random, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
from llm_backend import generate
cache = json.load(open(os.path.join(ROOT, "data", "jd_struct_cache.json"), encoding="utf-8"))
rows = json.load(open(os.path.join(ROOT, "data", "agent_loop_last.json"), encoding="utf-8"))[:5]
facts = (cache.get("resume") or {}).get("facts") or []
def brief(r):
    st = cache.get(r.get("url")) or {}
    return "%s｜%s｜%s｜要求：%s" % (r.get("company"), r.get("title"), r.get("salary"),
                                  "、".join(st.get("skills") or [])[:50])
fact_txt = "；".join("%s(%s)" % (f.get("skill"), f.get("level")) for f in facts[:20])
PROMPT = """求职者能力：%s

A：%s
B：%s

只回答一个字母：A 或 B。不要解释。
"""
pairs = [(i, j) for i in range(5) for j in range(i+1, 5)]
random.seed(1); random.shuffle(pairs)
cnt = {"A": 0, "B": 0, "T": 0}
for a, b in pairs:
    raw = generate(PROMPT % (fact_txt, brief(rows[a]), brief(rows[b])), temperature=0.0, no_thinking=True)
    ch = (raw or "").strip()[:1].upper()
    cnt[ch if ch in "AB" else "T"] += 1
print("10 对结果分布:", cnt)
# 交换 A/B 再测 5 对，看是否跟位置
pairs2 = pairs[:5]
swap = 0
for a, b in pairs2:
    raw = generate(PROMPT % (fact_txt, brief(rows[b]), brief(rows[a])), temperature=0.0, no_thinking=True)
    ch = (raw or "").strip()[:1].upper()
    if ch == "A": swap += 1
print("交换位置后 5 对里仍选 A 的:", swap, "/5（若 ≈5，说明是位置偏差）")
