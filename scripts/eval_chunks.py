#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检索评测：30 条查询，整篇/chunk/RRF vs BM25"""
import json, sys, os, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import jieba
from rank_bm25 import BM25Okapi
from config import ROOT, EMBED_KIND
from embedder import encode

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
Vdoc = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))
chunks = json.load(open(os.path.join(ROOT, "data", "chunks.json"), encoding="utf-8"))
Vchunk = np.load(os.path.join(ROOT, "index", "chunks_emb_qwen.npy" if EMBED_KIND == "qwen" else "chunks_emb_bge.npy"))
url2idx = {d["url"]: i for i, d in enumerate(docs)}

SPEC = [
    ("搭建企业知识库问答系统的岗位", r"知识库|RAG|检索增强"),
    ("做模型推理加速和量化的岗位", r"量化|推理优化|推理加速|TensorRT|vLLM|推理性能"),
    ("做客服对话系统的岗位", r"智能客服|客服系统|对话系统|工单|坐席"),
    ("需要视觉语言模型经验的岗位", r"VLM|视觉语言|图文理解|多模态大模型"),
    ("需要做模型微调训练的岗位", r"微调|LoRA|SFT|训练框架|后训练"),
    ("要求熟悉 MCP 协议的岗位", r"MCP"),
    ("需要带团队的技术负责人岗位", r"技术负责人|团队管理|带团队|技术经理"),
    ("做工业质检或缺陷检测的岗位", r"工业质检|缺陷检测|质检"),
    ("做招聘或者简历筛选产品的岗位", r"招聘|简历|人才库|候选人"),
    ("做 AI Agent 平台的岗位", r"Agent平台|智能体平台|Agent 平台"),
    ("面向金融行业的解决方案岗位", r"银行|保险|证券|金融|信贷|风控"),
    ("做提示词工程的岗位", r"提示词|prompt|Prompt"),
    ("做数据采集和清洗的岗位", r"爬虫|数据采集|数据清洗|数据标注"),
    ("需要前端开发能力的大模型岗位", r"React|Vue|TypeScript|前端"),
    ("做语音识别或语音合成的岗位", r"ASR|语音识别|语音合成|TTS|唤醒"),
    ("做多智能体协作的岗位", r"多智能体|multi-agent|多 Agent"),
    ("需要向量数据库经验的岗位", r"向量数据库|Milvus|Qdrant|FAISS|Chroma|pgvector"),
    ("搭建大模型评测体系的岗位", r"评测|评估体系|badcase|benchmark|Benchmark"),
    ("做私有化部署交付的岗位", r"私有化|本地部署|一体机|信创|内网"),
    ("要求发表论文的算法研究岗", r"论文|顶会|NeurIPS|CVPR|ICML|ICLR"),
    ("做数字人或虚拟主播的岗位", r"数字人|虚拟人|虚拟主播"),
    ("做电商内容生成的岗位", r"电商|商品|营销文案|内容生成"),
    ("面向医疗行业的岗位", r"医疗|医院|临床|病历|医学"),
    ("做法律合同审查的岗位", r"法律|合同|法务|律所"),
    ("面向教育行业的岗位", r"教育|课程|学员|教学"),
    ("做推荐搜索算法的岗位", r"推荐算法|搜索|排序|召回|搜广推"),
    ("做流程自动化的岗位", r"RPA|流程自动化|自动化流程|工作流"),
    ("需要容器化部署经验的岗位", r"Docker|Kubernetes|K8s|容器"),
    ("做数据标注体系建设的岗位", r"数据标注|标注平台|标注体系|数据集构建"),
    ("做海外业务的岗位", r"海外|英语|国际化|跨境|出海"),
]

texts = [(d.get("company","")+" "+d.get("title","")+"\n"+d.get("jd","")) for d in docs]

def gold(pat):
    r = re.compile(pat, re.I)
    return set(i for i, t in enumerate(texts) if r.search(t))

def recall_at(rank, gs, k=5):
    if not gs: return None
    return len([i for i in rank[:k] if i in gs]) / min(len(gs), k)

def mrr(rank, gs):
    if not gs: return None
    for pos, idx in enumerate(rank[:10]):
        if idx in gs: return 1.0 / (pos + 1)
    return 0.0

qr = encode([q for q, _ in SPEC], is_query=True)
vs = qr @ Vdoc.T
doc_rank = [list(np.argsort(-vs[i])[:10]) for i in range(len(SPEC))]

tokenized = [list(jieba.cut_for_search(t)) for t in texts]
bm25 = BM25Okapi(tokenized)
bm25_rank = []
for q, _ in SPEC:
    s = bm25.get_scores(list(jieba.cut_for_search(q)))
    bm25_rank.append(list(np.argsort(-s)[:10]))

chunk_sims = qr @ Vchunk.T
chunk_rank = []
for i in range(len(SPEC)):
    order = np.argsort(-chunk_sims[i])[:50]
    best = {}
    for ci in order:
        jid = chunks[ci]["job_id"]
        if jid not in best or chunk_sims[i][ci] > best[jid]:
            best[jid] = float(chunk_sims[i][ci])
    ranked = sorted(best.items(), key=lambda x: -x[1])
    chunk_rank.append([url2idx[j] for j, _ in ranked if j in url2idx][:10])

def rrf(lists, k=60):
    scores = {}
    for rank in lists:
        for pos, idx in enumerate(rank):
            scores[idx] = scores.get(idx, 0) + 1.0 / (k + pos + 1)
    return [i for i, _ in sorted(scores.items(), key=lambda x: -x[1])]

rrf2 = [rrf([doc_rank[i], chunk_rank[i]]) for i in range(len(SPEC))]
rrf3 = [rrf([doc_rank[i], chunk_rank[i], bm25_rank[i]]) for i in range(len(SPEC))]

golds = [gold(pat) for _, pat in SPEC]
def avg(ranks, fn):
    vals = [fn(ranks[i], golds[i]) for i in range(len(SPEC)) if golds[i]]
    return float(np.mean(vals)) if vals else 0.0

print("查询数:", len(SPEC))
for name, ranks in [("整篇向量", doc_rank), ("chunk聚合", chunk_rank), ("RRF两路", rrf2), ("RRF三路", rrf3), ("BM25单独", bm25_rank)]:
    print(f"{name}: recall@5 {avg(ranks, recall_at):.3f}  recall@10 {avg(ranks, lambda r,g: recall_at(r,g,10)):.3f}  MRR {avg(ranks, mrr):.3f}")
