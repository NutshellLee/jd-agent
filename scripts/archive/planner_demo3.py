# -*- coding: utf-8 -*-
"""计划器 v3：关键词表扩展 + 交集(AND)解析 + 区域分布输出"""
import json, re, sys, time
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from llm_backend import generate

JOBS = json.load(open(r"D:\Study\projects\jd-agent\data\jd_final_new.json", encoding="utf-8"))
AREAS = ["南山区", "福田区", "宝安区", "龙岗区", "罗湖区", "龙华区", "坪山区", "盐田区", "光明区", "深圳"]
KW = ["MCP", "RAG", "LangGraph", "LangChain", "多智能体", "Function Calling", "Python",
      "向量数据库", "语音", "ASR", "TTS", "智能体", "Agent", "多模态", "微调", "LoRA", "大模型", "LLM"]

def parse(q):
    must = [w for w in KW if w.lower() in q.lower()]
    exp = None
    m = re.search(r"(\d+)\s*[-到]\s*(\d+)\s*年", q)
    if m: exp = (int(m.group(1)), int(m.group(2)))
    area = next((a for a in AREAS if a in q), None)
    sal = None
    mm = re.search(r"(\d+)\s*K\s*以上", q)
    if mm: sal = int(mm.group(1))
    mode = "count" if re.search(r"(几家|多少家|多少个|多少条)", q) else ("list" if re.search(r"(哪些|分别是谁|名单)", q) else "search")
    return {"must": must, "exp": exp, "area": area, "salary_min": sal,
            "uniq_company": "公司" in q or "几家" in q, "want_area": "区" in q and "哪个区" in q, "mode": mode}

def match(j, c):
    t = ((j.get("jd") or "") + " " + (j.get("title") or "")).lower()
    if c["must"] and not all(w.lower() in t for w in c["must"]): return False
    if c["exp"]:
        mm = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", j.get("exp") or "")
        if not mm or not (int(mm.group(1)) <= c["exp"][0] and c["exp"][1] <= int(mm.group(2))): return False
    if c["area"] and c["area"] not in str(j.get("area") or ""): return False
    if c["salary_min"]:
        mm = re.match(r"(\d+)-(\d+)K", j.get("salary") or "")
        if not mm or int(mm.group(1)) < c["salary_min"]: return False
    return True

def execute(q, c):
    hits = [j for j in JOBS if match(j, c)]
    if c["uniq_company"]:
        seen, uniq = set(), []
        for j in hits:
            k = j.get("company")
            if k in seen: continue
            seen.add(k); uniq.append(j)
        hits = uniq
    return hits

def render(c, hits):
    cond = []
    if c["must"]: cond.append("同时含 " + " + ".join(c["must"]))
    if c["exp"]: cond.append("经验 %d-%d 年" % c["exp"])
    if c["area"]: cond.append(c["area"])
    if c["salary_min"]: cond.append("薪资 %dK 以上" % c["salary_min"])
    lines = []
    if c["mode"] == "count":
        lines.append("共 %d %s满足条件（%s）" % (len(hits), "家公司" if c["uniq_company"] else "个岗位", "、".join(cond)))
    else:
        lines.append("%s（%s）共 %d 个：" % ("岗位", "、".join(cond), len(hits)))
    if c["want_area"] and hits:
        dist = Counter(str(j.get("area") or "未知") for j in hits).most_common(5)
        lines.append("区域分布：" + "，".join("%s %d" % (a, n) for a, n in dist))
    for j in hits[:5]:
        lines.append("- %s | %s | %s | %s | %s" % (j.get("company"), j.get("title"), j.get("salary"), j.get("exp"), j.get("area")))
    if len(hits) > 5:
        lines.append("（只列前 5 条，共 %d 条）" % len(hits))
    return "\n".join(lines)

QS = [
 "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？",
 "南山区的 RAG 岗位、要求 3-5 年、薪资 25K 以上，有哪些？",
 "公司同时做语音和智能体的岗位有多少家，都在哪个区？",
]
for q in QS:
    t0 = time.time()
    c = parse(q)
    hits = execute(q, c)
    print("\n" + "=" * 56)
    print("Q:", q)
    print("解析:", c)
    print(render(c, hits))
    print("用时 %.1fs" % (time.time() - t0))
