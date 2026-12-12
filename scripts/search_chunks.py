#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chunk 级检索 + job 聚合"""
import json, sys, os, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT, EMBED_KIND
from embedder import encode

chunks = json.load(open(os.path.join(ROOT, "data", "chunks.json"), encoding="utf-8"))
emb_file = os.path.join(ROOT, "index", "chunks_emb_qwen.npy" if EMBED_KIND == "qwen" else "chunks_emb_bge.npy")
V = np.load(emb_file)

def search_jobs(q, k=5, top_chunks=50):
    t0 = time.time()
    qv = encode(q, is_query=True)
    t1 = time.time()
    sims = (qv @ V.T)[0]
    order = np.argsort(-sims)[:top_chunks]
    t2 = time.time()
    best = {}
    for i in order:
        jid = chunks[i]["job_id"]
        if jid not in best or sims[i] > best[jid][0]:
            best[jid] = (float(sims[i]), [int(i)])
        elif len(best[jid][1]) < 2:
            best[jid][1].append(int(i))
    ranked = sorted(best.items(), key=lambda x: -x[1][0])[:k]
    return ranked, (t1-t0), (t2-t1)

if __name__ == "__main__":
    q = "我想找能自己搭 Agent 平台的岗位，学历不是重点"
    ranked, enc_t, search_t = search_jobs(q)
    print(f"查询编码 {enc_t*1000:.1f}ms · chunk检索 {search_t*1000:.3f}ms")
    for jid, (score, idxs) in ranked:
        c = chunks[idxs[0]]
        print(f"\n{score:.3f}  {c['company']} | {c['title']} | {c['salary']}")
        print(f"  命中段落({c['section']}): {c['text'][:80]}...")
