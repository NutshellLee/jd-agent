
# -*- coding: utf-8 -*-
import sys, io, os, json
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
tok = AutoTokenizer.from_pretrained(MODEL); model = AutoModel.from_pretrained(MODEL).eval()
def embed(bs):
    inp = tok(bs, padding=True, truncation=True, max_length=256, return_tensors="pt")
    with torch.no_grad(): out = model(**inp)
    return torch.nn.functional.normalize(out.last_hidden_state[:,0], p=2, dim=1).numpy()
tokens = [list(jieba.cut_for_search(d["text"])) for d in docs]
bm25 = BM25Okapi(tokens)

Q = [
 "搭建企业知识库问答系统的岗位",
 "做模型推理加速和量化的岗位",
 "做客服对话系统的岗位",
 "需要视觉语言模型经验的岗位",
 "需要做模型微调训练的岗位",
 "要求熟悉 MCP 协议的岗位",
 "需要带团队的技术负责人岗位",
 "做工业质检或缺陷检测的岗位",
 "做招聘或者简历筛选产品的岗位",
 "需要熟悉 vLLM 或 TensorRT 的岗位",
]
pool = {}
for q in Q:
    qv = embed([q])[0]
    vidx = [int(i) for i in np.argsort(-(V @ qv))[:5]]
    b = np.array(bm25.get_scores(list(jieba.cut_for_search(q))))
    bidx = [int(i) for i in np.argsort(-b)[:5]]
    cand = []
    for i in vidx + bidx:
        if i not in cand: cand.append(i)
    pool[q] = cand
    print("\n### " + q)
    for i in cand:
        d = data[i]
        print(f"[{i}] {d.get('name')} | {(d.get('jobTitle') or '')[:26]} | {d.get('salary')} | {docs[i]['text'][:70].replace(chr(10),' ')}")
json.dump(pool, open(os.path.join(ROOT, "index", "pool_b1.json"), "w", encoding='utf-8'), ensure_ascii=False)
