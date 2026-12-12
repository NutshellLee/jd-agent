#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快速评测：向量分数阈值代理相关性，秒级出结果（不调 LLM）"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from config import ROOT, EMBED_KIND
from embedder import encode

V = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
THRESHOLD = 0.55

QUERIES = [
    "双休 做多模态的岗位", "50K 以上的 AI 岗位", "不要外包公司的岗位",
    "15-30K 的 RAG 岗位 本科", "深圳 3 年经验 本科 做 Agent 的岗位",
    "20K 以上 不要求大厂背景的 RAG 岗位", "南山科技园的 AI 岗位",
    "接受应届生的 AI 岗位", "要求 5 年以上经验的 AI 岗位",
    "要求 Docker K8s 的 AI 岗位", "要求英语好的 AI 岗位",
    "要求带团队的 AI 岗位", "要求产品思维的技术岗",
    "15K 左右的新人 AI 岗位", "福田区的 AI 岗位",
]

t0 = time.time()
qr = encode(QUERIES, is_query=True)
scores = qr @ V.T
rel = 0
for i, q in enumerate(QUERIES):
    top = np.sort(scores[i])[-5:][::-1]
    hits = int((top >= THRESHOLD).sum())
    rel += hits
    print(f"{hits}/5 (top5 max {top[0]:.2f}) {q[:22]}")
print(f"\n阈值 {THRESHOLD} 下 precision@5 代理: {rel}/{len(QUERIES)*5} = {rel/(len(QUERIES)*5):.3f} 耗时 {time.time()-t0:.1f}s")
