#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建整篇索引：用 embedder 编码 1535 条文档 -> index/jd_emb_<kind>.npy"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT, EMBED_KIND
from embedder import encode

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
texts = [(d.get("company","")+" "+d.get("title","")+"\n"+d.get("jd","")) for d in docs]
t0 = time.time()
V = encode(texts, is_query=False)
out = os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy")
np.save(out, V)
print(f"{len(texts)} 条 -> {out} {V.shape} 用时 {time.time()-t0:.0f}s")
