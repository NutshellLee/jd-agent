# -*- coding: utf-8 -*-
"""向量库对照：numpy 暴力检索 vs Qdrant 本地模式，同一批 query 比延迟和 top5 重合度"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import numpy as np

E = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy"))
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
print("向量矩阵:", E.shape, "| 文档:", len(docs))

qs = json.load(open(os.path.join(ROOT, "data", "eval_answer_set.json"), encoding="utf-8"))["questions"]
queries = [q.get("q") or q.get("question") for q in qs][:50]
print("query 数:", len(queries), "| 示例:", queries[0])

from embedder import encode
t0 = time.time()
Q = encode(queries, is_query=True)
print("编码 50 条 query: %.1fs" % (time.time() - t0))

def top5_numpy(v):
    s = E @ v
    idx = np.argpartition(-s, 5)[:5]
    return list(idx[np.argsort(-s[idx])])

# numpy 计时
t0 = time.time()
np_results = [top5_numpy(Q[i]) for i in range(len(Q))]
np_ms = (time.time() - t0) / len(Q) * 1000
print("numpy 平均每 query: %.2f ms" % np_ms)

# Qdrant 本地模式
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
c = QdrantClient(":memory:")
c.recreate_collection(collection_name="jobs", vectors_config=VectorParams(size=E.shape[1], distance=Distance.COSINE))
t0 = time.time()
B = 256
for s0 in range(0, len(E), B):
    pts = [PointStruct(id=i, vector=E[i].tolist(),
                       payload={"company": (docs[i].get("company") if i < len(docs) else "") or "",
                                "title": (docs[i].get("title") if i < len(docs) else "") or ""})
           for i in range(s0, min(s0 + B, len(E)))]
    c.upsert(collection_name="jobs", points=pts, wait=True)
print("灌入 %d 条: %.1fs" % (len(E), time.time() - t0))

t0 = time.time()
qd_results = [[p.id for p in c.query_points(collection_name="jobs", query=Q[i].tolist(), limit=5).points] for i in range(len(Q))]
qd_ms = (time.time() - t0) / len(Q) * 1000
print("qdrant 平均每 query: %.2f ms" % qd_ms)

same = sum(1 for a, b in zip(np_results, qd_results) if list(a) == list(b))
print("top5 完全一致: %d / %d" % (same, len(Q)))
ov = [len(set(a) & set(b)) / 5 for a, b in zip(np_results, qd_results)]
print("top5 平均重合率: %.3f" % (sum(ov) / len(ov)))
