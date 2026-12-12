# -*- coding: utf-8 -*-
"""试点：用 LLM 把 50 条 JD 抽成结构化要求，看质量与成本。"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
from llm_backend import generate, stats

JOBS = json.load(open(ROOT + r"\data\jd_final_new.json", encoding="utf-8"))
sample = [j for j in JOBS if j.get("jd") and len(j["jd"]) > 200][:50]

PROMPT = """从这段招聘 JD 里抽取要求，输出 JSON。

JD：
%s

只输出 JSON：
{"skills": ["必须掌握的技能或技术，每个不超过 6 个字"],
 "years": "经验年限要求，没有写 '不限'",
 "edu": "学历要求，没有写 '不限'",
 "type": "岗位类型：应用开发/算法研究/产品/测试/运维/其他",
 "plus": ["加分项，最多 3 个"]}
"""

out, t0 = [], time.time()
for i, j in enumerate(sample, 1):
    raw = generate(PROMPT % (j["jd"][:1200]), temperature=0.0, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    rec = {"company": j.get("company"), "title": j.get("title")}
    if m:
        try:
            d = json.loads(m.group(0))
            rec.update({"skills": d.get("skills", [])[:8], "years": d.get("years"), "edu": d.get("edu"),
                        "type": d.get("type"), "plus": d.get("plus", [])[:3]})
        except Exception:
            rec["parse_error"] = True
    else:
        rec["parse_error"] = True
    out.append(rec)
    if i <= 5 or rec.get("parse_error"):
        print("%2d %s | %s" % (i, rec.get("title"), json.dumps({k: rec.get(k) for k in ("skills", "years", "type")}, ensure_ascii=False)))
print("\n抽取 %d 条，失败 %d 条，用时 %.1fs" % (len(out), sum(1 for r in out if r.get("parse_error")), time.time() - t0))
print("调用统计:", stats(), flush=True)
json.dump(out, open(ROOT + r"\data\jd_struct_pilot50.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
