# -*- coding: utf-8 -*-
"""严格模式：把问题里的硬条件变成代码过滤，不靠大模型自觉"""
import json, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from filter_search import search_filtered

MUST = ["MCP", "RAG", "LangGraph", "LangChain", "多智能体", "Function Calling", "Python", "向量数据库"]

def extract(q):
    must = [w for w in MUST if w.lower() in q.lower()]
    exp = None
    m = re.search(r"(\d+)\s*[-到]\s*(\d+)\s*年", q)
    if m: exp = (int(m.group(1)), int(m.group(2)))
    return must, exp

def strict(q, k=5):
    must, exp = extract(q)
    res, p, sem, n, reasons = search_filtered(q, 80)
    hits = []
    for score, meta in res:
        txt = ((meta.get("jd") or "") + " " + (meta.get("title") or "")).lower()
        if must and not any(w.lower() in txt for w in must):
            continue
        if exp:
            e = meta.get("exp") or ""
            mm = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", e)
            if mm:
                if not (int(mm.group(1)) <= exp[0] and exp[1] <= int(mm.group(2))):
                    continue
            elif "不限" not in e:
                continue
        hits.append(meta)
        if len(hits) >= k: break
    return must, exp, hits, n

q = "要求 MCP 且 3-5 年经验的岗位有几家，分别是谁？"
must, exp, hits, n = strict(q)
print("问题：", q)
print("识别出的硬条件：必须含 %s，经验 %s" % (must, exp))
print("检索候选 %d 条，严格过滤后 %d 条" % (n, len(hits)))
for i, m in enumerate(hits, 1):
    print(" %d. %s | %s | %s | %s" % (i, m.get("company"), m.get("title"), m.get("salary"), m.get("exp")))
if not hits:
    print(" 没有完全满足的岗位（这就是答案，而不是拿近似的凑数）")
