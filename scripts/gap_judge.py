#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精判：对差距榜前 5 逐岗判断能否胜任，含要求程度核对，理由必须引原文"""
import json, os, re, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from llm_backend import generate

cache = json.load(open(os.path.join(ROOT, "data", "jd_struct_cache.json"), encoding="utf-8"))
facts = (cache.get("resume") or {}).get("facts") or []
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}

env = dict(os.environ, GOAL_GAP="0.6", GOAL_SALARY="25", GOAL_TARGET="5", PYTHONIOENCODING="utf-8")
subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "agent_loop.py")], cwd=ROOT, env=env,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
rows = json.load(open(os.path.join(ROOT, "data", "agent_loop_last.json"), encoding="utf-8"))[:5]

fact_txt = "；".join("%s（%s）" % (f.get("skill"), f.get("level")) for f in facts[:25])
PROMPT = """你是招聘评审。根据简历事实和岗位原文判断能不能胜任。

简历证据：%s

岗位：%s｜%s
JD 节选：%s

只输出 JSON：
{"verdict": "胜任|勉强|不够格",
 "why": "不超过 40 字，引用 JD 原文一处",
 "level_check": "不超过 30 字，说明岗位要求的掌握程度与简历证据是否匹配",
 "gap": "缺什么，没有写 无"}
"""

print("精判前 5：\n")
ok = 0
for i, r in enumerate(rows, 1):
    jd = (JOBS.get(r.get("url")) or {}).get("jd") or ""
    seg = jd[:1200].replace("\n", " ")
    raw = generate(PROMPT % (fact_txt, r.get("company"), r.get("title"), seg), temperature=0.0, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    d = {}
    if m:
        try: d = json.loads(m.group(0))
        except Exception: d = {}
    print("%d. %s | %s | 差距 %.2f" % (i, r.get("company"), r.get("title"), r.get("gap", 0)))
    print("   判定: %s | 理由: %s" % (d.get("verdict"), d.get("why")))
    print("   程度核对: %s | 缺口: %s\n" % (d.get("level_check"), d.get("gap")))
    if d.get("verdict"): ok += 1
print("成功判定 %d/5" % ok)
