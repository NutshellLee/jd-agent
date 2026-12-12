
# -*- coding: utf-8 -*-
import sys, io, os, time, json, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np, torch
from transformers import AutoTokenizer, AutoModel

DATA = r"D:\Study\_boss_data\merged.json"
MODEL = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"
OUT = r"D:\Study\projects\jd-agent\index"

data = json.load(open(DATA, encoding='utf-8'))
def clean(d):
    t = (d.get('jobTitle') or '')
    # 标题脏的丢弃，用 JD 前 60 字代替
    if len(t) > 30 or any(c in t for c in "。；：\n,") or t.endswith("：") or t.endswith("。"):
        t = ""
    body = (d.get('jd') or '').replace('\n', ' ')
    intro = (d.get('intro') or '').replace('\n', ' ')
    return (t + " " + intro + " " + body).strip()[:900]

texts = [clean(d) for d in data]
print("docs:", len(texts), "| 平均字数:", round(sum(len(t) for t in texts)/len(texts)))

tok = AutoTokenizer.from_pretrained(MODEL)
model = AutoModel.from_pretrained(MODEL).eval()

def embed(batch, max_len=512):
    inp = tok(batch, padding=True, truncation=True, max_length=max_len, return_tensors="pt")
    with torch.no_grad():
        out = model(**inp)
    cls = out.last_hidden_state[:, 0]
    return torch.nn.functional.normalize(cls, p=2, dim=1).cpu().numpy()

t0 = time.time()
vecs = []
B = 32
for i in range(0, len(texts), B):
    vecs.append(embed(texts[i:i+B]))
V = np.vstack(vecs).astype(np.float32)
print("encoding s:", round(time.time()-t0,1), "| shape:", V.shape)

np.save(os.path.join(OUT, "jd_emb.npy"), V)
json.dump([{"name": d.get("name"), "jobTitle": d.get("jobTitle"), "salary": d.get("salary"), "text": txt}
           for d, txt in zip(data, texts)], open(os.path.join(OUT, "jd_docs.json"), "w", encoding='utf-8'), ensure_ascii=False)
print("saved")

# 查询对比
queries = [
 "我想找能落地 Agent 应用开发的岗位，最好有私有化部署经验",
 "语音识别背景想转大模型应用开发，什么岗位适合",
 "RAG 知识库 向量检索 检索增强生成",
 "一体机 本地部署 私有化 客户现场交付",
]
qvec = embed(queries)
print("\n=== 向量检索 top3 ===")
for qi, q in enumerate(queries):
    scores = V @ qvec[qi]
    idx = np.argsort(-scores)[:3]
    print("\nQ:", q)
    for i in idx:
        d = data[i]
        print(f"  {scores[i]:.3f} | {d.get('name')} | {(d.get('jobTitle') or '')[:30]} | {d.get('salary')}")
