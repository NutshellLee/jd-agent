# -*- coding: utf-8 -*-
"""LLM 判官按 rubric 给 40 对「简历×岗位」打 0/1/2 -> data/match_labels_ai.json"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from llm_backend import generate

resume = open(os.path.join(ROOT, "data", "resume_text.txt"), encoding="utf-8").read()[:1200]
data = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
jobs = data["jobs"][:40]
meta = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))
jd_by_url = {m.get("url"): (m.get("jd") or "")[:900] for m in meta}
print("准备完成，岗位 %d 个，描述索引 %d 条" % (len(jobs), len(jd_by_url)), flush=True)

RUBRIC = """你是招聘匹配评审。给一份简历和一个岗位打分，输出严格 JSON。

打分标准（按顺序判断）：
- 2 分：可投。方向对（Agent/RAG/大模型应用/语音工程），经验落得进去（1-3 年、3-5 年、经验不限），地点深圳，职责与 3.5 年经验匹配。
- 1 分：部分匹配。方向对但有 1 项硬伤：要 5-10 年、偏算法研究/训练、要 Java/Go 主导、专家/架构师级、地点在外地。
- 0 分：不匹配。方向不符（纯视觉图像、纯语音算法研究、产品经理、销售、讲师、外包驻场、测试运维）、经验差 5 年以上、实习/应届。

简历要点：{resume}

岗位：公司 {company}｜{title}｜{salary}｜{exp}｜{area}
岗位描述：{jd}

只输出 JSON：{{"rel": 0 或 1 或 2, "why": "不超过 15 个字"}}
"""
out = []
t0 = time.time()
for i, j in enumerate(jobs, 1):
    prompt = RUBRIC.format(resume=resume, company=j.get("company") or "", title=j.get("title") or "",
                           salary=j.get("salary") or "", exp=j.get("exp") or "", area=j.get("area") or "",
                           jd=jd_by_url.get(j.get("url"), "")[:900])
    raw = ""
    try:
        raw = generate(prompt, temperature=0.0, no_thinking=True)
    except Exception as e:
        print(i, "call fail", e, flush=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    rec = {"idx": i, "company": j.get("company"), "title": j.get("title"), "url": j.get("url")}
    rec["rel"], rec["why"] = None, ""
    if m:
        try:
            d = json.loads(m.group(0))
            rec["rel"] = int(d.get("rel")); rec["why"] = str(d.get("why") or "")[:30]
        except Exception:
            pass
    out.append(rec)
    print("%2d rel=%s %-22s %s" % (i, rec["rel"], (j.get("title") or "")[:22], rec["why"]), flush=True)
json.dump(out, open(os.path.join(ROOT, "data", "match_labels_ai.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print("done %.1fs" % (time.time() - t0), Counter(r["rel"] for r in out), flush=True)
