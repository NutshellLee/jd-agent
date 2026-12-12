
# -*- coding: utf-8 -*-
import json, sys, io, os, re, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np
from transformers import AutoTokenizer, AutoModel
import torch
from llama_cpp import Llama

ROOT = r"D:\Study\projects\jd-agent"
EMB = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"
LLM = r"D:\Study\projects\voice-rag\models\Qwen3.5-9B-Q4_K_M.gguf"

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding='utf-8'))
V = np.load(os.path.join(ROOT, "index", "jd_emb_final.npy"))
etok = AutoTokenizer.from_pretrained(EMB); emod = AutoModel.from_pretrained(EMB).eval()
def emb(q):
    inp = etok([q], padding=True, truncation=True, max_length=128, return_tensors="pt")
    with torch.no_grad(): o = emod(**inp)
    return torch.nn.functional.normalize(o.last_hidden_state[:,0], p=2, dim=1).numpy()

llm = Llama(model_path=LLM, n_gpu_layers=-1, n_ctx=4096, n_batch=512, verbose=False)

def judge(question, doc):
    p = f"""判断下面这个岗位是否符合提问人的求职意图。
只输出「是」或「否」，不要解释。

求职者想问：{question}

岗位：{doc['company']} | {doc['title']}
描述：{(doc.get('jd') or '')[:700]}
"""
    out = llm.create_chat_completion(messages=[{"role":"user","content":p}], max_tokens=8, temperature=0)
    t = out["choices"][0]["message"]["content"].strip()
    return t.startswith("是")

QS = [
    "我想找能自己搭 Agent 平台的岗位，学历不是重点",
    "哪些岗位要求做 RAG 知识库，需要什么经验",
    "深圳做模型部署的岗位要会什么",
    "我想找偏工程的岗位，不要纯算法研究",
    "有没有做语音识别的岗位",
    "想找做多智能体协作的岗位",
    "找做大模型应用落地的岗位",
    "有没有要求会 MCP 协议的岗位",
    "想找做评测或者数据质量方向的岗位",
    "找偏产品经理方向的大模型岗位",
]

K = 5
rows = []
judge_time = 0.0
for q in QS:
    v = emb(q); s = (v @ V.T)[0]; idx = np.argsort(-s)[:K]
    flags = []
    for i in idx:
        t0 = time.time()
        ok = judge(q, docs[i])
        judge_time += time.time() - t0
        flags.append((ok, float(s[i]), docs[i]['company'], docs[i]['title']))
    good = sum(1 for f in flags if f[0])
    rows.append({"q": q, "good": good, "k": K, "top": [{"ok": f[0], "score": round(f[1],3), "company": f[2], "title": f[3][:40]} for f in flags]})
    print(f"\n问: {q}")
    for f in flags:
        print(f"  {'是' if f[0] else '否'}  {f[1]:.3f}  {f[2]} | {f[3][:36]}")
    print(f"  命中 {good}/{K}")

avg = sum(r['good'] for r in rows) / (len(rows)*K)
print(f"\n=== 模型判定的 precision@5: {avg:.3f} ===")
print(f"判定耗时合计 {judge_time:.0f} 秒，平均 {judge_time/(len(rows)*K):.2f} 秒/条")
json.dump(rows, open(os.path.join(ROOT, "data", "llm_judge_result.json"), "w", encoding='utf-8'), ensure_ascii=False, indent=1)
