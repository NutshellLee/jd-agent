#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""无偏评测：50 条查询，LLM 判官批量判断 top5 是否相关"""
import json, os, sys, time, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from config import ROOT, EMBED_KIND
from embedder import encode
from llm_backend import generate

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
V = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))

QUERIES = [
    "要求熟悉 Milvus 向量数据库的岗位",
    "做 LangChain 开发的岗位",
    "要求熟悉 vLLM 推理加速的岗位",
    "用 TensorRT 部署模型的岗位",
    "要求会 RAGAS 评测框架的岗位",
    "不要外包公司的岗位",
    "不想做纯算法研究的岗位",
    "不要求硕士学历的 AI 岗位",
    "不加班的小公司 AI 岗",
    "深圳 3 年经验 本科 做 Agent 的岗位",
    "20K 以上 不要求大厂背景的 RAG 岗位",
    "双休 做多模态的岗位",
    "小团队 直接汇报老板的 AI 岗位",
    "我想试试看自己能不能搞个智能体平台",
    "有没有那种从零开始搭 AI 团队的机会",
    "想找个能天天和大模型打交道的活儿",
    "不想再写增删改查了 想转 AI",
    "有没有公司是真在做产品的不是套壳",
    "想找老板懂技术的 AI 岗",
    "做医疗影像 AI 的岗位",
    "做金融风控大模型的岗位",
    "做教育行业 AI 产品的岗位",
    "做工业质检视觉的岗位",
    "做跨境电商 AI 应用的岗位",
    "做 AI Agent 平台架构的岗位",
    "做 RAG 知识库的岗位",
    "做语音识别落地的岗位",
    "做数字人直播的岗位",
    "做大模型微调训练的岗位",
    "要求高并发经验的 AI 岗位",
    "要求 Docker K8s 的 AI 岗位",
    "要求英语好的 AI 岗位",
    "要求带团队的 AI 岗位",
    "要求产品思维的技术岗",
    "接受应届生的 AI 岗位",
    "要求 5 年以上经验的 AI 岗位",
    "专科也能投的 AI 岗位",
    "要求发表过论文的 AI 岗位",
    "50K 以上的 AI 岗位",
    "15K 左右的新人 AI 岗位",
    "南山科技园的 AI 岗位",
    "福田区的 AI 岗位",
    "大厂的 AI 应用岗位",
    "创业公司的 AI 核心岗位",
    "国企的 AI 岗位",
    "用 Python 做 AI 服务的岗位",
    "用 Go 做 AI 后端的岗位",
    "做前端 AI 应用的岗位",
    "做智能客服的岗位",
    "做具身智能的岗位",
]

def judge_batch(q, ds):
    lines = []
    for i, d in enumerate(ds, 1):
        lines.append(f"{i}. {d.get('company','')} | {d.get('title','')} | {(d.get('jd') or '')[:200]}")
    header = "判断以下岗位是否符合求职者的查询意图。每个岗位输出一行：编号 相关/不相关。\n查询：" + q + "\n\n岗位列表：\n"
    prompt = header + "\n".join(lines) + "\n\n只输出编号和判断，不要解释。"
    for attempt in range(3):
        try:
            out = generate(prompt, temperature=0.1)
            rel = set()
            for line in out.splitlines():
                m = re.match(r"\s*(\d+)\s*[:：]?\s*(.+)", line.strip())
                if m and ("相关" in m.group(2)) and ("不相关" not in m.group(2)):
                    rel.add(int(m.group(1)) - 1)
            return rel
        except Exception:
            time.sleep(2)
    return set()

qr = encode(QUERIES, is_query=True)
scores = qr @ V.T
total = 0
rel = 0
t0 = time.time()
for i, q in enumerate(QUERIES):
    idx = np.argsort(-scores[i])[:5]
    ds = [docs[j] for j in idx]
    hit_set = judge_batch(q, ds)
    hits = len(hit_set)
    total += 5
    rel += hits
    print(f"[{i+1}/50] {q[:22]}... 命中 {hits}/5", flush=True)
print(f"\n精确率 precision@5: {rel/total:.3f} ({rel}/{total})")
print(f"耗时 {time.time()-t0:.0f}s")
