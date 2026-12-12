#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Qwen3-Embedding-0.6B vs bge-m3：30 条查询 recall@5 对照"""
import json, sys, os, re, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModel
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT

MODEL_DIR = r"D:\Study\projects\jd-agent\models\models--Qwen--Qwen3-Embedding-0.6B\snapshots"
if os.path.isdir(MODEL_DIR):
    subs = [os.path.join(MODEL_DIR, d) for d in os.listdir(MODEL_DIR)]
    if subs: MODEL_DIR = subs[0]
assert os.path.exists(os.path.join(MODEL_DIR, "config.json")), f"模型目录不对: {MODEL_DIR}"

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
texts = [(d.get('company','')+' '+d.get('title','')+'\n'+d.get('jd','')) for d in docs]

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

def gold(pat):
    r = re.compile(pat, re.I)
    return set(i for i, t in enumerate(texts) if r.search(t))

def recall_at(rank, gs, k=5):
    if not gs: return None
    return len([i for i in rank[:k] if i in gs]) / min(len(gs), k)

print("加载模型:", MODEL_DIR)
tok = AutoTokenizer.from_pretrained(MODEL_DIR, padding_side="left")
mod = AutoModel.from_pretrained(MODEL_DIR, trust_remote_code=True, torch_dtype=torch.float16).eval()
if torch.cuda.is_available(): mod = mod.cuda()

def last_token_pool(h, mask):
    left = (mask[:, -1].sum() == mask.shape[0])
    if left: return h[:, -1]
    lens = mask.sum(dim=1) - 1
    return h[torch.arange(h.shape[0]), lens]

def encode(batch, queries=False):
    if queries:
        batch = [f"Instruct: Given a web search query, retrieve relevant passages\nQuery: {t}" for t in batch]
    inp = tok(batch, padding=True, truncation=True, max_length=512, return_tensors="pt")
    if torch.cuda.is_available(): inp = {k: v.cuda() for k, v in inp.items()}
    with torch.no_grad(): out = mod(**inp)
    emb = last_token_pool(out.last_hidden_state, inp["attention_mask"])
    return torch.nn.functional.normalize(emb, p=2, dim=1).float().cpu().numpy()

t0 = time.time()
doc_vecs = []
for i in range(0, len(texts), 32):
    doc_vecs.append(encode(texts[i:i+32]))
V = np.vstack(doc_vecs)
print(f"文档编码 {V.shape} 用时 {time.time()-t0:.0f}s")

qv = encode([q for q, _ in SPEC], queries=True)
scores = qv @ V.T
rr = [list(np.argsort(-scores[i])[:10]) for i in range(len(SPEC))]
vals = []
for i, (q, pat) in enumerate(SPEC):
    gs = gold(pat)
    a = recall_at(rr[i], gs)
    if a is not None: vals.append(a)
print(f"Qwen3-Embedding-0.6B recall@5: {np.mean(vals):.3f}")
print(f"对照 bge-m3（同评测）: 0.620")
