#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""简历匹配全部岗位：给能投的岗位、薪资范围、能力差距"""
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT, EMBED_KIND
from embedder import encode
import numpy as np

v = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))

RESUME = ("3.5 年 AI 应用工程经验。计算机科学本科 + 人工智能硕士。"
          "语音：基于 FunASR 封装 ASR 服务（离线/实时/2pass，FastAPI + WebSocket，CPU/GPU Docker），CPU 端 CER 0.099952；"
          "自建唤醒数据集 11,055 正样本 / 90,854 负样本，验证集准确率 0.9954；Paraformer 武汉话方言微调；"
          "Jetson Orin NX 与算能 SE7 端侧适配 piper-tts、PaddleOCR。"
          "国产化：算能、寒武纪加速卡部署 ASR/TTS。"
          "提示词：约 200 条标注用例，智能分拣与关键词提取准确率 93 到 98。"
          "交付：5 台 AI 数字员工一体机，现场调优、外设选型、硬件验收。"
          "评测：效果跟踪（时延、稳定性、准确率），回归测试与异常 case 分析。")

qv = encode(RESUME, is_query=True)
sc = (qv @ v.T)[0]
idx = np.argsort(-sc)[:15]
print("简历匹配 top15 岗位：")
salaries = []
for rank, i in enumerate(idx, 1):
    d = docs[i]
    print(f"{rank}. {sc[i]:.3f} | {d.get('company','')} | {d.get('title','')} | {d.get('salary','')} | {d.get('exp','')} | {d.get('edu','')}")
    s = str(d.get("salary") or "")
    import re
    m = re.match(r"(\d+)-(\d+)K", s)
    if m: salaries.append((int(m.group(1)), int(m.group(2))))

if salaries:
    lows = [x[0] for x in salaries]; highs = [x[1] for x in salaries]
    print()
    print(f"匹配岗位薪资范围：{min(lows)}-{max(highs)}K，中位下限 {sorted(lows)[len(lows)//2]}K，中位上限 {sorted(highs)[len(highs)//2]}K")

# 能力差距：高频要求里简历没有的
from collections import Counter
req_words = ["RAG","Agent","LangChain","LlamaIndex","Milvus","向量数据库","rerank","评测","微调","多模态","高并发","Docker","K8s","产品思维","业务"]
c = Counter()
for i in idx:
    t = (docs[i].get("jd") or "") + (docs[i].get("title") or "")
    for w in req_words:
        if w in t: c[w] += 1
print()
print("匹配岗位高频要求（简历覆盖检查）：")
for w, n in c.most_common():
    cover = "有" if w in RESUME else "缺"
    print(f"  {w}: {n} 个岗位提到 | 简历: {cover}")
