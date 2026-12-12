#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rerank 精排：bge-reranker-v2-m3 对候选逐对打分重排"""
import os, sys, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT

_model = None
_tok = None
_path = None

def find_model():
    global _path
    if _path:
        return _path
    root = os.path.join(ROOT, "models")
    if not os.path.isdir(root):
        return None
    for d in os.listdir(root):
        if "reranker" in d.lower():
            snaps = os.path.join(root, d, "snapshots")
            if os.path.isdir(snaps):
                subs = [os.path.join(snaps, s) for s in os.listdir(snaps)]
                if subs:
                    _path = subs[0]
                    return _path
    return None

_lock = threading.Lock()

def _load():
    if _model is not None:
        return _tok, _model
    with _lock:
        if _model is not None:
            return _tok, _model
        return _load_locked()

def _load_locked():
    global _model, _tok
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    p = find_model()
    if not p:
        raise RuntimeError("reranker 模型未下载")
    _tok = AutoTokenizer.from_pretrained(p)
    _model = AutoModelForSequenceClassification.from_pretrained(p, torch_dtype=torch.float16)
    _model.eval()
    if torch.cuda.is_available():
        _model = _model.cuda()
    return _tok, _model

def rerank(query, candidates, k=5, top_n=20):
    """candidates: list[dict]，含 company/title/jd；返回重排后的前 k（无模型时原样返回）"""
    if not candidates:
        return candidates
    try:
        import torch
        tok, model = _load()
    except Exception:
        return candidates[:k]
    cands = candidates[:top_n]
    pairs = [(query, (c.get("company","") + " " + c.get("title","") + " " + (c.get("jd") or ""))[:1500]) for c in cands]
    scores = []
    with torch.no_grad():
        for i in range(0, len(pairs), 8):
            batch = pairs[i:i+8]
            inp = tok([p[0] for p in batch], [p[1] for p in batch], padding=True, truncation=True, max_length=512, return_tensors="pt")
            if torch.cuda.is_available():
                inp = {k2: v.cuda() for k2, v in inp.items()}
            out = model(**inp)
            s = out.logits.view(-1).float().cpu().numpy()
            scores.extend(s.tolist())
    order = sorted(range(len(cands)), key=lambda i: -scores[i])
    return [cands[i] for i in order[:k]]

if __name__ == "__main__":
    print("model path:", find_model())
