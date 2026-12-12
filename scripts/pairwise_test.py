# -*- coding: utf-8 -*-
"""成对比较实验：模型在 20 对岗位里选更适合的，与加减分排序对比"""
import json, os, random, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
from llm_backend import generate

cache = json.load(open(os.path.join(ROOT, "data", "jd_struct_cache.json"), encoding="utf-8"))
last = json.load(open(os.path.join(ROOT, "data", "agent_loop_last.json"), encoding="utf-8"))
facts = (cache.get("resume") or {}).get("facts") or []
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}

# 用 gap 榜前 10 作为候选（agent_loop_last 只有前 5，补一轮全量排序）
import subprocess
env = dict(os.environ, GOAL_GAP="0.95", GOAL_SALARY="10", GOAL_TARGET="10", PYTHONIOENCODING="utf-8")
subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "agent_loop.py")], cwd=ROOT, env=env,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
rows = json.load(open(os.path.join(ROOT, "data", "agent_loop_last.json"), encoding="utf-8"))[:10]
print("候选 %d 个" % len(rows))

def brief(i, r):
    st = cache.get(r.get("url")) or {}
    return "%s. %s｜%s｜%s｜要求：%s" % (i, r.get("company"), r.get("title"), r.get("salary"),
                                      "、".join(st.get("skills") or [])[:60])

fact_txt = "；".join("%s(%s)" % (f.get("skill"), f.get("level")) for f in facts[:20])
random.seed(42)
pairs = [(i, j) for i in range(len(rows)) for j in range(i+1, len(rows))]
random.shuffle(pairs)
pairs = pairs[:20]

PROMPT = """求职者能力：%s

A：%s
B：%s

只回答一个字母：A 或 B（哪个岗位更适合他），不适合给平局可答 T。不要解释。
"""
wins = [0] * len(rows)
tie = 0
for a, b in pairs:
    raw = generate(PROMPT % (fact_txt, brief("A", rows[a]), brief("B", rows[b])), temperature=0.0, no_thinking=True)
    ch = (raw or "").strip()[:1].upper()
    if ch == "A": wins[a] += 1
    elif ch == "B": wins[b] += 1
    else: tie += 1
print("对数 %d，平局 %d" % (len(pairs), tie))
print("\n加减分排序 vs 成对胜场：")
order = sorted(range(len(rows)), key=lambda i: -wins[i])
for rank, i in enumerate(order, 1):
    print("  成对第%d（胜 %d）| 加减分第%d | %s｜%s｜差距 %.2f" % (
        rank, wins[i], i+1, rows[i].get("company"), rows[i].get("title"), rows[i].get("gap", 0)))
top3_score = set(range(3))
top3_pair = set(order[:3])
print("\n前 3 重合：", len(top3_score & top3_pair), "/3")
