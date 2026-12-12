# -*- coding: utf-8 -*-
"""推理式推荐：给 20 条候选，要求分组、取舍、推 3 个，并说明排除理由。对比打分排序的重合度。"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
import agent as A
from llm_backend import generate

resume = open(r"D:\Study\projects\jd-agent\data\resume_text.txt", encoding="utf-8").read()
rec = A.tool_recommend_jobs(resume, top=20)
jobs = rec.get("jobs") or []
print("候选 %d 条，打分前 3：%s" % (len(jobs), " / ".join(str(j.get("company")) for j in jobs[:3])))

lines = []
for i, j in enumerate(jobs, 1):
    lines.append("%d. %s｜%s｜%s｜%s｜命中:%s｜缺:%s" % (
        i, j.get("company"), j.get("title"), j.get("salary"), j.get("exp"),
        "、".join((j.get("matched") or [])[:5]) or "无", "、".join((j.get("missing") or [])[:3]) or "无"))

PROMPT = """你是求职顾问，要在这 %d 个岗位里为求职者做取舍。

求职者：3.5 年 AI 应用工程经验，语音（ASR/TTS/唤醒）+ 大模型应用（RAG/Agent/评测）落地，2 个 ToB 客户共 5 台一体机交付，深圳，硕士。目标：转 Agent 应用方向，薪资希望 25K 以上。

候选岗位：
%s

要求：
1. 按方向分成 2 到 3 组（例如：Agent 应用、语音工程、算法研究），每组一句话说明这组是什么。
2. 从所有候选里选 3 个最值得投的，每个给出：为什么选它（引用岗位里的具体点）、它比同组其他岗位强在哪。
3. 明确说出：哪些方向应该排除，为什么。

只输出 JSON：
{"groups":[{"name":"...","desc":"..."}],
 "top3":[{"company":"...","title":"...","why":"...","better_than":"..."}],
 "exclude":[{"direction":"...","reason":"..."}]}
"""

t0 = time.time()
raw = generate(PROMPT % (len(jobs), "\n".join(lines)), temperature=0.3, no_thinking=True)
dt = time.time() - t0
m = re.search(r"\{.*\}", raw or "", re.S)
d = {}
if m:
    try: d = json.loads(m.group(0))
    except Exception as e: print("parse fail", e)
print("推理用时 %.1fs" % dt)
print("\n== 分组 ==")
for g in d.get("groups") or []:
    print(" -", g.get("name"), "：", g.get("desc"))
print("\n== 推荐 3 个 ==")
for t in d.get("top3") or []:
    print(" -", t.get("company"), "|", t.get("title"))
    print("    为什么:", t.get("why"))
    print("    强在同组:", t.get("better_than"))
print("\n== 排除 ==")
for e in d.get("exclude") or []:
    print(" -", e.get("direction"), "：", e.get("reason"))
# 与打分前 3 的重合
score_top3 = [str(j.get("company")) for j in jobs[:3]]
reason_top3 = [str(t.get("company")) for t in (d.get("top3") or [])]
print("\n重合度: 推理推荐 %s vs 打分前3 %s -> %d/3" % (reason_top3, score_top3,
      len(set(score_top3) & set(reason_top3))))
json.dump(d, open(r"D:\Study\projects\jd-agent\data\reason_rec.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
