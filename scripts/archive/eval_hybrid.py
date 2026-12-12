
# -*- coding: utf-8 -*-
import json, sys, io, os, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import numpy as np, jieba
from rank_bm25 import BM25Okapi
from transformers import AutoTokenizer, AutoModel
import torch

ROOT = r"D:\Study\projects\jd-agent"
data = json.load(open(r"D:\Study\_boss_data\merged.json", encoding='utf-8'))
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs.json"), encoding='utf-8'))
V = np.load(os.path.join(ROOT, "index", "jd_emb.npy"))
clean = json.load(open(os.path.join(ROOT, "index", "clean_ids.json")))
MODEL = r"D:\Study\projects\voice-rag\models\ms-cache\models\BAAI--bge-m3\snapshots\master"
tok = AutoTokenizer.from_pretrained(MODEL); model = AutoModel.from_pretrained(MODEL).eval()
def embed(bs):
    inp = tok(bs, padding=True, truncation=True, max_length=256, return_tensors="pt")
    with torch.no_grad(): out = model(**inp)
    return torch.nn.functional.normalize(out.last_hidden_state[:,0], p=2, dim=1).numpy()
tokens = [list(jieba.cut_for_search(d["text"])) for d in docs]
bm25 = BM25Okapi(tokens)

SPEC = json.load(open(os.path.join(ROOT, "index", "spec.json"), encoding='utf-8')) if os.path.exists(os.path.join(ROOT,"index","spec.json")) else None

SPEC = [
 ("搭建企业知识库问答系统的岗位", r"知识库|RAG|检索增强"),
 ("做模型推理加速和量化的岗位", r"量化|推理优化|推理加速|TensorRT|vLLM|推理性能"),
 ("做客服对话系统的岗位", r"智能客服|客服系统|对话系统|工单|坐席"),
 ("需要视觉语言模型经验的岗位", r"VLM|视觉语言|图文理解|多模态大模型"),
 ("需要做模型微调训练的岗位", r"微调|LoRA|SFT|训练框架|后训练"),
 ("要求熟悉 MCP 协议的岗位", r"MCP"),
 ("需要带团队的技术负责人岗位", r"技术负责人|团队管理|带团队|技术经理|负责人"),
 ("做工业质检或缺陷检测的岗位", r"工业质检|缺陷检测|质检"),
 ("做招聘或者简历筛选产品的岗位", r"招聘|简历|人才库|候选人"),
 ("做 AI Agent 平台的岗位", r"Agent平台|智能体平台|Agent 平台|Agent OS"),
 ("面向金融行业的解决方案岗位", r"银行|保险|证券|金融|信贷|风控"),
 ("做提示词工程的岗位", r"提示词|prompt|Prompt"),
 ("做数据采集和清洗的岗位", r"爬虫|数据采集|数据清洗|数据标注"),
 ("需要前端开发能力的大模型岗位", r"React|Vue|TypeScript|前端"),
 ("做语音识别或语音合成的岗位", r"ASR|语音识别|语音合成|TTS|唤醒"),
 ("做多智能体协作的岗位", r"多智能体|multi-agent|多 Agent|多智能体协作"),
 ("需要向量数据库经验的岗位", r"向量数据库|Milvus|Qdrant|FAISS|Chroma|pgvector"),
 ("搭建大模型评测体系的岗位", r"评测|评估体系|badcase|benchmark|Benchmark"),
 ("做私有化部署交付的岗位", r"私有化|本地部署|一体机|信创|内网"),
 ("要求发表论文的算法研究岗", r"论文|顶会|NeurIPS|CVPR|ICML|ICLR"),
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
    return set(i for i in clean if r.search((data[i].get('jobTitle') or '') + ' ' + (data[i].get('jd') or '')))

def rrf(rank_lists, k=60, topn=5):
    score = {}
    for rl in rank_lists:
        for rank, i in enumerate(rl):
            score[i] = score.get(i, 0.0) + 1.0 / (k + rank + 1)
    return [i for i, _ in sorted(score.items(), key=lambda x: -x[1])[:topn]]

res = {"vector": [], "bm25": [], "hybrid": []}
for q, pat in SPEC:
    g = gold(pat)
    if len(g) < 3: continue
    qv = embed([q])[0]
    vrank = [int(i) for i in np.argsort(-(V @ qv))[:30]]
    bs = np.array(bm25.get_scores(list(jieba.cut_for_search(q))))
    brank = [int(i) for i in np.argsort(-bs)[:30]]
    h = rrf([vrank, brank], topn=5)
    for name, lst in (("vector", vrank[:5]), ("bm25", brank[:5]), ("hybrid", h)):
        res[name].append(len(set(lst) & g) / min(5, len(g)))

n = len(res["vector"])
print(f"有效查询: {n}")
for k in ("vector", "bm25", "hybrid"):
    print(f"{k:8s} recall@5 = {sum(res[k])/n:.3f}")
