# -*- coding: utf-8 -*-
"""检索演示：三句查询，top5 岗位"""
import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT, EMBED_KIND
from embedder import encode

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding='utf-8'))
emb_file = os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy")
V = np.load(emb_file)

def search(q, k=5):
    v = encode(q, is_query=True)
    s = (v @ V.T)[0]
    idx = np.argsort(-s)[:k]
    return [(float(s[i]), docs[i]) for i in idx]

QS = [
    "我想找能自己搭 Agent 平台的岗位，学历不是重点",
    "哪些岗位要求做 RAG 知识库，需要什么经验",
    "深圳做模型部署的岗位要会什么",
]
res = {}
for q in QS:
    hits = search(q, 5)
    res[q] = [{"score": round(s, 3), "company": d['company'], "title": d['title']} for s, d in hits]

json.dump(res, open(os.path.join(ROOT, "data", "search_demo.json"), "w", encoding='utf-8'), ensure_ascii=False, indent=1)
for q, hs in res.items():
    print("\n问:", q)
    for h in hs:
        print(f"  {h['score']}  {h['company']} | {h['title'][:40]}")
