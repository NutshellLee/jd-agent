
# -*- coding: utf-8 -*-
import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np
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

for q in ["搭建企业知识库问答系统的岗位", "做工业质检或缺陷检测的岗位"]:
    qv = embed([q])[0]
    s = V @ qv
    idx = np.argsort(-s)[:5]
    print("\n### " + q)
    for i in idx:
        d = data[i]
        print(f"  {s[i]:.3f} | {d.get('name')} | {(d.get('jobTitle') or '')[:24]} | {docs[i]['text'][:60].replace(chr(10),' ')}")

# 看看答案集里这些词的 JD 是否真的相关
print("\n=== 含'知识库'的 JD 抽样（答案集成员）===")
import re
r = re.compile("知识库|RAG|检索增强")
cnt = 0
for i, d in enumerate(data):
    if r.search((d.get('jobTitle') or '') + ' ' + (d.get('jd') or '')):
        cnt += 1
        if cnt <= 4:
            print(f"  {d.get('name')} | {(d.get('jobTitle') or '')[:22]} | {(d.get('jd') or '')[:70].replace(chr(10),' ')}")
print("含关键词总数:", cnt)
