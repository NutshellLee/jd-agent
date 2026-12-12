
# -*- coding: utf-8 -*-
import json, sys, io, os, time
import numpy as np
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from config import ROOT
from config import MODEL_PATH as MODEL

import torch
from transformers import AutoTokenizer, AutoModel
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
model = AutoModel.from_pretrained(MODEL, trust_remote_code=True).eval()

data = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding='utf-8'))
texts = [(d.get('company','') + ' ' + d.get('title','') + '\n' + d.get('jd',''))[:2000] for d in data]
print("待编码:", len(texts))

@torch.no_grad()
def embed(batch):
    inp = tok(batch, padding=True, truncation=True, max_length=1024, return_tensors='pt')
    out = model(**inp)
    v = out.last_hidden_state[:, 0]  # CLS pooling（bge-m3 的 1_Pooling 配置）
    v = torch.nn.functional.normalize(v, p=2, dim=1)
    return v.cpu().numpy()

BATCH = 8
embs = []
t0 = time.time()
for i in range(0, len(texts), BATCH):
    embs.append(embed(texts[i:i+BATCH]))
    if (i // BATCH) % 10 == 0:
        print(f"{i}/{len(texts)}  {round(time.time()-t0,1)}s", flush=True)
E = np.vstack(embs).astype('float32')
np.save(os.path.join(ROOT, "index", "jd_emb_final.npy"), E)
json.dump(data, open(os.path.join(ROOT, "index", "jd_docs_final.json"), "w", encoding='utf-8'), ensure_ascii=False)

print("完成: 矩阵", E.shape, "| 耗时", round(time.time()-t0, 1), "秒")
print("范数检查:", float(np.linalg.norm(E[0])))
