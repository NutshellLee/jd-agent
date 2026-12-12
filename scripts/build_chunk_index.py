#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 chunks 生成向量（embedder）-> index/chunks_emb_<kind>.npy"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT, EMBED_KIND
from embedder import encode

chunks = json.load(open(os.path.join(ROOT, "data", "chunks.json"), encoding="utf-8"))
texts = [c["text"] for c in chunks]
t0 = time.time()
V = encode(texts, is_query=False)
out = os.path.join(ROOT, "index", "chunks_emb_qwen.npy" if EMBED_KIND == "qwen" else "chunks_emb_bge.npy")
np.save(out, V)
print(f"chunks {len(texts)} -> {out} {V.shape} 用时 {time.time()-t0:.0f}s")
