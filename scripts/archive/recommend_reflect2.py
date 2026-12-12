# -*- coding: utf-8 -*-
"""推荐反思 v2：理由引用岗位要求；缺什么必须基于缺失技能；只做前 3 条"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
import agent as A
from llm_backend import generate

resume = open(r"D:\Study\projects\jd-agent\data\resume_text.txt", encoding="utf-8").read()
rec = A.tool_recommend_jobs(resume, top=3)
JOBS = {j.get("url"): j for j in json.load(open(r"D:\Study\projects\jd-agent\data\jd_final_new.json", encoding="utf-8"))}

REASON = """你是求职顾问，只依据给定信息作答，不许编造。

求职者简历（节选）：%s

岗位：{company}｜{title}｜{salary}｜{exp}
岗位原文（节选）：{jd}
已命中技能：{matched}
缺失技能：{missing}

要求：
1. why 必须引用岗位原文里的 1 到 2 个具体要求，说明为什么匹配；禁止复述简历。
2. gap 必须基于「缺失技能」说明差距；缺失技能为空时才允许写「岗位要求已覆盖」。
3. 每条不超过 40 字。

只输出 JSON：{{"why": "...", "gap": "..."}}
"""

t0 = time.time()
for j in rec.get("jobs") or []:
    jd = (JOBS.get(j.get("url"), {}) or {}).get("jd") or ""
    prompt = REASON % resume[:800]
    prompt = prompt.replace("{company}", str(j.get("company"))).replace("{title}", str(j.get("title")))
    prompt = prompt.replace("{salary}", str(j.get("salary"))).replace("{exp}", str(j.get("exp")))
    prompt = prompt.replace("{jd}", jd[:600]).replace("{matched}", "、".join(j.get("matched") or []) or "无")
    prompt = prompt.replace("{missing}", "、".join(j.get("missing") or []) or "无")
    raw = generate(prompt, temperature=0.2, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    d = {}
    if m:
        try: d = json.loads(m.group(0))
        except Exception: pass
    print("\n%s | %s | %s" % (j.get("company"), j.get("title"), j.get("salary")))
    print("  为什么推：", d.get("why", "(空)"))
    print("  缺什么：", d.get("gap", "(空)"))
print("\n耗时 %.1fs" % (time.time() - t0))
