
# -*- coding: utf-8 -*-
import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np
from transformers import AutoTokenizer, AutoModel
import torch

ROOT = r"D:\Study\projects\jd-agent"
EMB = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding='utf-8'))
V = np.load(os.path.join(ROOT, "index", "jd_emb_final.npy"))
etok = AutoTokenizer.from_pretrained(EMB); emod = AutoModel.from_pretrained(EMB).eval()

def emb(q):
    inp = etok([q], padding=True, truncation=True, max_length=128, return_tensors="pt")
    with torch.no_grad(): o = emod(**inp)
    return torch.nn.functional.normalize(o.last_hidden_state[:,0], p=2, dim=1).numpy()

def search(q, k=5):
    s = (emb(q) @ V.T)[0]; idx = np.argsort(-s)[:k]
    return [(float(s[i]), docs[i]) for i in idx]

QS = [
    "我想找能自己搭 Agent 平台的岗位，学历不是重点",
    "找偏工程落地的岗位，不要纯算法研究",
    "有没有要求会 MCP 协议的岗位",
]
out = []
for q in QS:
    rows = []
    for s, d in search(q, 5):
        rows.append({
            "score": round(s, 3),
            "company": d.get('company',''),
            "title": d.get('title',''),
            "tags": d.get('tags') or [],
            "area": d.get('area',''),
            "jd_head": (d.get('jd') or '')[:260].replace("\n", " "),
        })
    out.append({"q": q, "rows": rows})

json.dump(out, open(os.path.join(ROOT, "data", "judge_input.json"), "w", encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
