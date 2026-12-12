# -*- coding: utf-8 -*-
"""差距 v3：过滤信息不足 + 证据归一化 + 可比性标注。复用缓存，不再调模型。"""
import json, os, re, sys
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
CACHE = os.path.join(ROOT, "data", "jd_struct_cache.json")
cache = json.load(open(CACHE, encoding="utf-8"))
ms = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}
facts = (cache.get("resume") or {}).get("facts") or []
cands = ms["jobs"]

SYN = {"pytorch": ["torch", "pytorch"], "c++": ["c++", "cpp", "c/c++"], "asr": ["asr", "语音识别"],
       "tts": ["tts", "语音合成"], "agent": ["agent", "智能体"], "rag": ["rag", "检索增强"],
       "llm": ["llm", "大模型"], "docker": ["docker", "容器"], "kws": ["kws", "唤醒"]}

def norm(s):
    return str(s or "").strip().lower().replace(" ", "")

def skill_match(a, b):
    a, b = norm(a), norm(b)
    if not a or not b: return False
    if a in b or b in a: return True
    for k, alts in SYN.items():
        if any(x in a for x in alts) and any(x in b for x in alts):
            return True
    return False

def level(skill):
    best = 0.0
    for f in facts:
        if skill_match(f.get("skill"), skill):
            best = max(best, {"强": 1.0, "中": 0.6, "弱": 0.3}.get(f.get("level"), 0.3))
    return best

def sal_low(s):
    m = re.match(r"(\d+)-(\d+)K", s or "")
    return int(m.group(1)) if m else None

rows, dropped = [], []
for c in cands:
    url = c.get("url")
    jd = (JOBS.get(url) or {}).get("jd") or ""
    st = cache.get(url)
    if not st or not st.get("skills"):
        dropped.append((c, "无抽取")); continue
    if len(jd) < 150:
        dropped.append((c, "原文<150字")); continue
    if len(st["skills"]) < 3:
        dropped.append((c, "要求<3条")); continue
    if "深圳" not in str(c.get("area") or "") and c.get("area"):
        continue
    sl = sal_low(c.get("salary"))
    if sl is not None and sl < 20:
        continue
    if st.get("type") in ("产品", "测试", "运维"):
        continue
    req = st["skills"][:8]
    got = sum(level(s) for s in req) / len(req)
    rows.append({"company": c.get("company"), "title": c.get("title"), "salary": c.get("salary"),
                 "exp": c.get("exp"), "type": st.get("type"), "reqn": len(req),
                 "gap": round(1 - got, 3), "missing": [s for s in req if level(s) == 0],
                 "note": "要求少，可能虚低" if len(req) < 5 else ""})
rows.sort(key=lambda x: x["gap"])
print("剔除:", len(dropped), "| 原因分布:", Counter(r for _, r in dropped).most_common())
print("有效候选:", len(rows))
print("\n== 差距 v3 前 5 ==")
for i, r in enumerate(rows[:5], 1):
    print("\n%d. %.3f | %s | %s | %s | %s | 要求%d条 %s" % (
        i, r["gap"], r["company"], r["title"], r["salary"], r["exp"], r["reqn"], r["note"]))
    print("   还缺:", "、".join(r["missing"]) or "无")

# 与上一版对比
old = {"北京某中型人工智能公司": "1", "深圳涌泉创新科技": "2", "杭州某小型人工智能公司": "3"}
print("\n上一版前 5 的公司:", " / ".join(list(old)[:3]))
print("本版前 5 的公司:", " / ".join(str(r["company"]) for r in rows[:5]))
out = ["# 差距最小岗位 v3（2026-12-11）", "",
       "过滤规则：JD 原文 <150 字、抽取要求 <3 条、非深圳、薪资下限 <20K、产品/测试/运维岗，均剔除。",
       "证据匹配：小写归一 + 中英同义（PyTorch/torch、C++/cpp、ASR/语音识别、RAG/检索增强 等）。",
       "剔除 %d 个，有效候选 %d 个。" % (len(dropped), len(rows)), ""]
for i, r in enumerate(rows[:10], 1):
    out += ["## %d. %s | %s（差距 %.3f%s）" % (i, r["company"], r["title"], r["gap"], "，" + r["note"] if r["note"] else ""),
            "- %s｜%s｜%s｜要求 %d 条" % (r["salary"], r["exp"], r["type"], r["reqn"]),
            "- 还缺：%s" % ("、".join(r["missing"]) or "无"), ""]
open(r"D:\Study\差距最小岗位-v3-20261211.md", "w", encoding="utf-8").write("\n".join(out))
print("\n报告: D:\\Study\\差距最小岗位-v3-20261211.md")
