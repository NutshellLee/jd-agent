# -*- coding: utf-8 -*-
# 重建向量索引（GPU 优先）。用法：
#   python scripts/build_index_v2.py [输入json] [输出npy] [输出docs]
import json, os, sys, time
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModel

ROOT = r"D:\Study\projects\jd-agent"
MODEL = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "jd_final_new.json")
out_emb = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "index", "jd_emb_final.npy")
out_docs = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "index", "jd_docs_final.json")

data = json.load(open(src, encoding="utf-8"))
print("待编码:", len(data))

dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
model = AutoModel.from_pretrained(MODEL, trust_remote_code=True).eval().to(dev)
print("设备:", dev)

texts = [((d.get("company","") + " " + d.get("title","") + "\n" + d.get("jd",""))[:2000]) for d in data]
BATCH = 16
embs = []
t0 = time.time()
with torch.no_grad():
    for i in range(0, len(texts), BATCH):
        inp = tok(texts[i:i+BATCH], padding=True, truncation=True, max_length=1024, return_tensors="pt")
        inp = {k: v.to(dev) for k, v in inp.items()}
        out = model(**inp)
        v = out.last_hidden_state[:, 0]
        v = torch.nn.functional.normalize(v, p=2, dim=1)
        embs.append(v.cpu().numpy())
        if (i // BATCH) % 10 == 0:
            print("  ", i, "/", len(texts), round(time.time() - t0, 1), "s", flush=True)

V = np.vstack(embs).astype("float32")
np.save(out_emb, V)
docs = [{"company": d.get("company",""), "title": d.get("title",""), "salary": d.get("salary",""),
         "keyword": d.get("keyword",""), "url": d.get("url",""), "jd": d.get("jd","")} for d in data]
json.dump(docs, open(out_docs, "w", encoding="utf-8"), ensure_ascii=False)
print("完成:", V.shape, "用时", round(time.time() - t0, 1), "秒")
