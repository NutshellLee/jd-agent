#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RAG 岗位市场分析：从 data/jd_final_new.json 生成 reports/rag_market_2026-12.md

口径：1535 条深圳 AI 岗位（BOSS 直聘采集）。命中 = 正文或标题或 keyword 字段含
RAG、检索增强、知识库问答、知识库检索、向量检索、向量数据库 任一。
"""
import json, os, re, collections, statistics

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "reports", "rag_market_2026-12.md")
M = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))


def has(t, *ws):
    t = t or ""
    return any(w.lower() in t.lower() for w in ws)


RAG_KW = ("RAG", "检索增强", "知识库问答", "知识库检索", "向量检索", "向量数据库")


def full(m):
    return (m.get("jd") or "") + " " + (m.get("title") or "") + " " + (m.get("keyword") or "")


RAG = [m for m in M if has(full(m), *RAG_KW)]
BODY = [m for m in M if has((m.get("jd") or "") + " " + (m.get("title") or ""), *RAG_KW)]


def sal(m):
    mm = re.match(r"(\d+)-(\d+)K", m.get("salary") or "")
    return (int(mm.group(1)) + int(mm.group(2))) / 2 if mm else None


def bucket(t):
    t = (t or "").lower()
    if "产品" in t or "pm" in t: return "产品经理"
    if "算法" in t or "研究员" in t or "科学家" in t: return "算法"
    if "解决方案" in t or "售前" in t or "交付" in t or "fde" in t: return "解决方案/交付"
    if "agent" in t or "智能体" in t: return "Agent 开发"
    if "应用" in t or "开发" in t or "全栈" in t or "工程师" in t: return "应用开发"
    return "其他"


def pct(n, d):
    return round(n / d * 100, 1) if d else 0.0


L = []
w = L.append
w("# RAG 岗位市场分析（深圳，2026-12）")
w("")
w("生成脚本：scripts/analyze_rag_market.py；数据：data/jd_final_new.json（1535 条深圳 AI 岗位，BOSS 直聘采集）。")
w("")
w("命中口径：正文或标题或 keyword 字段含 RAG、检索增强、知识库问答、知识库检索、向量检索、向量数据库 任一。")
w("")
w("## 1. 规模：RAG 是标配技能，不是独立岗位")
w("")
w("| 指标 | 数量 | 占比 |")
w("|---|---|---|")
rag_title = [m for m in M if "rag" in (m.get("title") or "").lower()]
kw = collections.Counter(m.get("keyword") for m in M)
w("| 提到 RAG 类词（含 keyword） | %d | %.1f%% |" % (len(RAG), pct(len(RAG), len(M))))
w("| 只看正文与标题 | %d | %.1f%% |" % (len(BODY), pct(len(BODY), len(M))))
w("| 标题里带 RAG | %d | %.1f%% |" % (len(rag_title), pct(len(rag_title), len(M))))
w("| 岗位分类标成「RAG 检索」 | %d | %.1f%% |" % (kw.get("RAG 检索", 0), pct(kw.get("RAG 检索", 0), len(M))))
w("")
w("## 2. 按职能（可归类 %d 条）" % len(BODY))
w("")
w("| 职能 | 数量 | 占比 | 薪中位(K) |")
w("|---|---|---|---|")
groups = collections.defaultdict(list)
for m in BODY:
    groups[bucket(m.get("title"))].append(m)
for k, v in sorted(groups.items(), key=lambda x: -len(x[1])):
    ss = [sal(x) for x in v if sal(x)]
    w("| %s | %d | %.1f%% | %.1f |" % (k, len(v), pct(len(v), len(BODY)), statistics.median(ss) if ss else 0))
all_s = [sal(m) for m in M if sal(m)]
rag_s = [sal(m) for m in BODY if sal(m)]
w("")
w("全量薪中位 %.1fK，RAG 相关 %.1fK（一半是应用/Agent 开发，拉低中位）。" % (statistics.median(all_s), statistics.median(rag_s)))
w("")
w("门槛：")
for f, name in (("exp", "经验"), ("edu", "学历"), ("area", "区域")):
    c = collections.Counter(m.get(f) or "未知" for m in BODY)
    top = "；".join("%s %d (%.1f%%)" % (k, v, pct(v, len(BODY))) for k, v in c.most_common(4))
    w("- %s：%s" % (name, top))
w("")
w("## 3. 企业实际要什么（JD 正文关键词命中率，n=%d）" % len(BODY))
w("")
w("| 要求 | 命中 | 命中率 |")
w("|---|---|---|")
SUB = [("上线/落地/交付", ("上线", "落地", "交付", "生产")),
       ("效果/评测/准确率", ("评测", "评估", "准确率", "召回率", "效果")),
       ("知识库/文档", ("知识库", "文档", "多文档")),
       ("召回/检索优化", ("召回", "检索", "召回率")),
       ("客服/问答场景", ("客服", "问答", "对话")),
       ("行业场景（医疗/金融/法律/工业）", ("医疗", "金融", "法律", "工业", "制造", "政务")),
       ("多模态", ("多模态", "multimodal")),
       ("rerank/重排", ("rerank", "重排", "精排")),
       ("query 改写", ("改写", "query", "意图")),
       ("chunk/切分", ("chunk", "切分", "分块"))]
for name, ws in SUB:
    n = sum(1 for m in BODY if has(m.get("jd"), *ws))
    w("| %s | %d | %.1f%% |" % (name, n, pct(n, len(BODY))))
w("")
w("## 4. 技术栈（n=%d）" % len(BODY))
w("")
w("| 技术 | 命中 | 命中率 |")
w("|---|---|---|")
TECH = [("Agent", ("agent", "智能体")),
        ("大模型（通用）", ("大模型", "llm", "语言模型")),
        ("LangChain/LlamaIndex", ("langchain", "llamaindex")),
        ("微调/LoRA", ("微调", "lora", "sft", "ptuning", "p-tuning")),
        ("Milvus/Faiss/pgvector", ("milvus", "faiss", "pgvector", "chroma", "weaviate", "qdrant")),
        ("embedding/向量化", ("embedding", "向量化", "bge", "bge-m3", "m3e")),
        ("rerank/重排", ("rerank", "重排", "精排")),
        ("知识图谱/GraphRAG", ("知识图谱", "neo4j")),
        ("高并发/分布式", ("高并发", "分布式", "qps")),
        ("ES/Elasticsearch", ("elasticsearch", " es ", "es检索"))]
for name, ws in TECH:
    n = sum(1 for m in BODY if has(m.get("jd"), *ws))
    w("| %s | %d | %.1f%% |" % (name, n, pct(n, len(BODY))))
w("")
w("## 5. JD 原文里的标准链路")
w("")
for q in ["熟悉 RAG 技术链路，包括文档解析、文本切分、Embedding、向量检索、重排与答案生成",
          "精通 RAG 全链路架构优化：Query改写、多路检索、图文检索、Reranker排序、上下文窗口裁剪、溯源体系",
          "有 RAG 链路（入库 → 召回 → 重排 → 引用）的实操经验，理解「带出处作答」的工程实现"]:
    w("> " + q)
    w("")
w("合起来：文档解析 → 切分 → embedding 入库 → 多路召回 → rerank → 上下文裁剪 → 带引用生成 → 评测（Ragas/DeepEval/黄金集）→ 私有化上线。")
w("")
w("## 6. 与本项目对照")
w("")
n_eval = sum(1 for m in BODY if has(m.get("jd"), "评测", "评估", "准确率", "效果"))
n_deploy = sum(1 for m in BODY if has(m.get("jd"), "上线", "落地", "交付", "生产"))
w("- 对得上：项目做的正是检索链路 + 评测；市场 %.1f%% 要求效果/评测。" % pct(n_eval, len(BODY)))
w("- 差在：%.1f%% 要求上线落地，项目单机 numpy、无服务化、无并发；经验门槛以 3-5 年为主。" % pct(n_deploy, len(BODY)))
w("")
w("## 7. 偏差")
w("")
w("- 关键词匹配有误报：产品经理 JD 顺带提 RAG 也计入；agent 子串匹配偏宽。")
w("- 按「含关键词」统计，不代表这些岗位只做 RAG。")
w("- 样本为深圳 BOSS 直聘采集，不代表全行业。")
w("")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write("\n".join(L))
print("wrote", OUT, len(L), "lines")
