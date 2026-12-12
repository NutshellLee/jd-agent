
# -*- coding: utf-8 -*-
import json, sys, io, os, re, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np, requests
from transformers import AutoTokenizer, AutoModel
import torch

ROOT = r"D:\Study\projects\jd-agent"
EMB = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"

# 读 key
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.env import get
KEY = get("DEEPSEEK_API_KEY")
BASE = get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = get("DEEPSEEK_MODEL", "deepseek-chat")
print("API key:", "OK" if KEY else "MISSING")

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
 "我想找能自己搭 Agent 平台的岗位",
 "有没有要求会 MCP 协议的岗位",
 "深圳做模型部署的岗位要会什么",
 "找偏工程落地的岗位，不要纯算法研究",
 "想找做 RAG 知识库的岗位",
 "有没有做语音识别的岗位",
 "想找做多智能体协作的岗位",
 "找做大模型应用落地的岗位",
 "想找做评测或者数据质量方向的岗位",
 "找偏产品经理方向的大模型岗位",
 "有没有不要求 985 学历的算法岗",
 "想找需要懂 LangChain 的岗位",
 "找做知识图谱的岗位",
 "有没有做大模型微调的岗位",
 "想找前端也要写的 AI 岗",
 "找做客服机器人的岗位",
 "有没有要求高并发的岗位",
 "想找需要写 Python 服务的岗位",
 "找做多模态的岗位",
 "有没有接受转行的 AI 岗",
]

def judge(q, d):
    prompt = ("判断下面这个岗位是否符合求职者的提问意图。只回答「是」或「否」。\n\n"
              f"求职者想问：{q}\n\n岗位：{d.get('company','')} | {d.get('title','')}\n"
              "描述：" + (d.get('jd') or '')[:500])
    r = requests.post(f"{BASE}/chat/completions",
        headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
        json={"model": MODEL, "messages": [{"role":"user","content":prompt}],
              "max_tokens": 8, "temperature": 0}, timeout=60)
    r.raise_for_status()
    t = r.json()["choices"][0]["message"]["content"].strip()
    return t.startswith("是")

rows = []
t0 = time.time()
for q in QS:
    hits = search(q, 5)
    flags = []
    for s, d in hits:
        try: ok = judge(q, d)
        except Exception as e: ok = None
        flags.append({"ok": ok, "score": round(s,3), "company": d.get('company',''), "title": d.get('title','')})
    good = sum(1 for f in flags if f["ok"])
    rows.append({"q": q, "good": good, "rows": flags})
    print(f"{good}/5  {q}")

total = sum(r["good"] for r in rows)
print(f"\n=== 总命中 {total}/{len(QS)*5} = {total/(len(QS)*5):.3f} ===")
print(f"耗时 {time.time()-t0:.0f} 秒")
json.dump(rows, open(os.path.join(ROOT, "data", "api_judge_result.json"), "w", encoding='utf-8'), ensure_ascii=False, indent=1)
