
# -*- coding: utf-8 -*-
import sys, io, os, json, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np, jieba
from rank_bm25 import BM25Okapi
from transformers import AutoTokenizer, AutoModel
import torch

ROOT = r"D:\Study\projects\jd-agent"
data = json.load(open(r"D:\Study\_boss_data\merged.json", encoding='utf-8'))
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs.json"), encoding='utf-8'))
V = np.load(os.path.join(ROOT, "index", "jd_emb.npy"))
MODEL = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"

tok = AutoTokenizer.from_pretrained(MODEL)
model = AutoModel.from_pretrained(MODEL).eval()
def embed(batch):
    inp = tok(batch, padding=True, truncation=True, max_length=256, return_tensors="pt")
    with torch.no_grad():
        out = model(**inp)
    return torch.nn.functional.normalize(out.last_hidden_state[:,0], p=2, dim=1).numpy()

tokens = [list(jieba.cut_for_search(d["text"])) for d in docs]
bm25 = BM25Okapi(tokens)

QUERIES = [
 "我想找能真正落地 Agent 的岗位，不是只写提示词那种",
 "有 RAG 知识库搭建经验的岗位",
 "需要做模型部署和推理优化的",
 "做智能客服或者对话机器人方向的",
 "要求会多模态或者视觉的",
]

pool = {}
for q in QUERIES:
    qv = embed([q])[0]
    vs = V @ qv
    vidx = list(np.argsort(-vs)[:5])
    bs = bm25.get_scores(list(jieba.cut_for_search(q)))
    bidx = list(np.argsort(-np.array(bs))[:5])
    cand = []
    for i in vidx + bidx:
        if i not in cand: cand.append(int(i))
    pool[q] = [{"i": i, "name": data[i].get("name"), "title": data[i].get("jobTitle"),
                "sal": data[i].get("salary"), "snip": docs[i]["text"][:110]} for i in cand]

json.dump(pool, open(os.path.join(ROOT, "index", "pool_batch1.json"), "w", encoding='utf-8'), ensure_ascii=False, indent=1)
for q, items in pool.items():
    print("\n### " + q)
    for c in items:
        print(f"[{c['i']}] {c['name']} | {c['title']} | {c['sal']}")
        print(f"    {c['snip']}")
