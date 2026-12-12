# -*- coding: utf-8 -*-
"""统一 embedding 编码：Qwen3-Embedding（last-token + instruction）或 bge-m3（CLS pooling）"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import threading
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModel
from config import EMBED_KIND, EMBED_PATH, EMBED_MODEL

_cache = {}
_lock = threading.Lock()

def _load():
    if "m" in _cache:
        return _cache["m"]
    with _lock:
        if "m" in _cache:
            return _cache["m"]
        return _load_locked()

def _load_locked():
    is_qwen = EMBED_KIND == "qwen"
    tok = AutoTokenizer.from_pretrained(EMBED_PATH, padding_side="left" if is_qwen else "right", trust_remote_code=True)
    mod = AutoModel.from_pretrained(EMBED_PATH, trust_remote_code=True, torch_dtype=torch.float16).eval()
    if torch.cuda.is_available():
        mod = mod.cuda()
    _cache["m"] = (tok, mod, is_qwen)
    return _cache["m"]

def encode(texts, is_query=False, batch_size=32, max_length=512):
    """texts: list[str] 或 str；返回 np.ndarray，已 L2 归一化"""
    if isinstance(texts, str):
        texts = [texts]
    tok, mod, is_qwen = _load()
    vecs = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        if is_qwen and is_query:
            batch = [f"Instruct: Given a web search query, retrieve relevant passages\nQuery: {t}" for t in batch]
        inp = tok(batch, padding=True, truncation=True, max_length=max_length, return_tensors="pt")
        if torch.cuda.is_available():
            inp = {k: v.cuda() for k, v in inp.items()}
        with torch.no_grad():
            out = mod(**inp)
        h = out.last_hidden_state
        emb = (h[:, -1] if is_qwen else h[:, 0]).float()
        emb = torch.nn.functional.normalize(emb, p=2, dim=1)
        vecs.append(emb.cpu().numpy())
    return np.vstack(vecs)
