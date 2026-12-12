
# -*- coding: utf-8 -*-
import json, sys, io, os, re, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np
from transformers import AutoTokenizer, AutoModel
import torch
# 生成统一走 DeepSeek API（本地 llama.cpp 被 Windows 智能应用控制拦截，见 EXPERIMENTS.md）

import sys as _s
_s.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT, EMBED_KIND
from embedder import encode

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding='utf-8'))
V = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))

def embed(q):
    return encode(q, is_query=True)


def _api_gen(prompt):
    import urllib.request
    env = {}
    for line in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    url = (env.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/") + "/chat/completions"
    body = json.dumps({"model": env.get("DEEPSEEK_MODEL") or "deepseek-chat",
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.3}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Authorization": "Bearer " + (env.get("DEEPSEEK_API_KEY") or ""),
        "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        j = json.loads(resp.read().decode("utf-8"))
    return j["choices"][0]["message"]["content"].strip()

def search(q, k=5):
    v = embed(q)
    scores = (v @ V.T)[0]
    idx = np.argsort(-scores)[:k]
    return [(float(scores[i]), docs[i]) for i in idx]

def answer(q, k=5):
    hits = search(q, k)
    ctx = ""
    for n, (s, d) in enumerate(hits, 1):
        ctx += f"[{n}] {d['company']} | {d['title']}\n{(d.get('jd') or '')[:600]}\n\n"
    prompt = f"""你是求职分析助手。下面是候选岗位资料，请根据资料回答用户问题。
只依据资料回答；资料里没有的信息就直说没有。回答控制在 200 字内，写明推荐哪几个岗位、为什么。

候选岗位：
{ctx}

用户问题：{q}
"""
    t0 = time.time()
    text = _api_gen(prompt)
    dt = time.time() - t0
    return text, hits, dt

QS = [
    "我想找能自己搭 Agent 平台的岗位，学历不是重点",
    "哪些岗位要求做 RAG 知识库，需要什么经验",
]
for q in QS:
    print("\n" + "="*60)
    print("问:", q)
    a, hits, dt = answer(q)
    print("检索 top5:")
    for s, d in hits:
        print(f"  {s:.3f}  {d['company']} | {d['title'][:40]}")
    print(f"\n回答（{dt:.1f} 秒）:\n{a}")
