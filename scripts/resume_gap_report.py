# -*- coding: utf-8 -*-
"""简历 vs 市场：生成 reports/resume_gap_2026-12.md
市场侧关键词命中率来自 data/jd_final_new.json 的 525 条 RAG 相关岗位；
简历侧证据由人工映射（避免子串误判），映射表在 ROWS 里。
"""
import json, os, re, zipfile, collections, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"D:\Study\projects\jd-agent"
OUT = os.path.join(ROOT, "reports", "resume_gap_2026-12.md")
M = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))


def has(t, *ws):
    t = t or ""
    return any(w.lower() in t.lower() for w in ws)


RAG_KW = ("RAG", "检索增强", "知识库问答", "知识库检索", "向量检索", "向量数据库")
BODY = [m for m in M if has((m.get("jd") or "") + " " + (m.get("title") or ""), *RAG_KW)]

# 简历正文
z = zipfile.ZipFile(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "resume.docx"))
xml = z.read("word/document.xml").decode("utf-8").replace("</w:p>", "\n")
RESUME = re.sub(r"\n{2,}", "\n", re.sub(r"<[^>]+>", "", xml))

# 市场词 -> (简历命中词, 覆盖判定, 备注)
ROWS = [
    ("RAG 检索", ("RAG", "检索增强", "知识库", "向量检索"), ("RAG（项目内知识库检索）",), "covered", "jd-agent 自建链路，但无企业知识库场景"),
    ("Agent / 智能体", ("agent", "智能体"), ("Agent", "LangGraph"), "covered", "jd-agent 工具循环 + LangGraph 编排"),
    ("大模型应用", ("大模型", "llm", "语言模型"), ("大模型应用", "Qwen3", "DeepSeek"), "covered", "应用层熟练，无底座训练"),
    ("Prompt / 提示工程", ("prompt", "提示词", "提示工程"), ("提示词", "提示工程"), "covered", "有 93%→98% 的量化结果"),
    ("微调 / LoRA", ("微调", "lora", "sft"), ("微调", "LoRA"), "partial", "只有语音模型微调，没有 LLM 微调"),
    ("效果 / 评测", ("评测", "评估", "准确率", "召回率", "效果"), ("LLM 应用评测", "评测"), "covered", "双判官、消融、留出集都在项目里跑过"),
    ("向量数据库 Milvus/Faiss/pgvector", ("milvus", "faiss", "pgvector", "chroma", "weaviate", "qdrant"), (), "missing", "只有 numpy 自建索引，没用过工业向量库"),
    ("LangChain / LlamaIndex", ("langchain", "llamaindex"), ("LangGraph",), "partial", "用过 LangGraph 编排，没用过 LangChain 检索生态"),
    ("多模态", ("多模态", "multimodal"), ("多模态", "AI 拍照"), "partial", "应用层调用，没有 VLM 训练/微调"),
    ("知识图谱 / GraphRAG", ("知识图谱", "neo4j"), (), "missing", "无"),
    ("高并发 / 分布式", ("高并发", "分布式", "qps"), (), "missing", "jd-agent 单进程，压测刚暴露问题"),
    ("Docker / 部署", ("docker", "k8s", "kubernetes", "部署"), ("Docker", "部署", "部署过"), "covered", "一体机、边缘设备、国产卡都部署过"),
    ("私有化 / 国产化", ("私有化", "国产化", "信创", "算能", "寒武纪"), ("国产化算力适配", "算能", "寒武纪"), "covered", "这是简历里比较稀缺的一项"),
    ("Python", ("python",), ("Python",), "covered", "主力语言"),
    ("Java / Go / C++", ("java", "golang", " go ", "c++"), ("C++",), "partial", "只有 C++ 和 Shell"),
    ("ES / Elasticsearch", ("elasticsearch", " es "), (), "missing", "无"),
    ("语音 ASR / TTS", ("asr", "tts", "语音识别", "语音合成"), ("ASR", "TTS", "SenseVoice", "FunASR"), "covered", "市场侧占比低，但这是简历最强的一项"),
    ("业务落地 / 客户交付", ("上线", "落地", "交付", "toB", "tob", "客户"), ("客户", "落地", "一体机"), "covered", "2 个 ToB 客户 5 台设备"),
    ("数据处理 / 数据集", ("数据清洗", "数据集", "标注"), ("数据集", "标注用例"), "covered", "自建数据集经验"),
    ("安全 / 合规", ("合规", "安全", "隐私"), (), "missing", "无"),
]

rows_out = []
tot_w = 0.0
got = 0.0
for name, mkt_kw, res_kw, verdict, note in ROWS:
    n = sum(1 for m in BODY if has(m.get("jd"), *mkt_kw))
    rate = n / len(BODY) * 100
    ev = "、".join(res_kw) if res_kw else "—"
    if res_kw:
        assert any(k in RESUME for k in res_kw), name
    score = {"covered": 1.0, "partial": 0.5, "missing": 0.0}[verdict]
    tot_w += rate
    got += rate * score
    rows_out.append((name, n, rate, verdict, ev, note))

coverage = got / tot_w * 100 if tot_w else 0

L = []
w = L.append
w("# 简历 vs 深圳 RAG 岗：差距表（2026-12）")
w("")
w("生成脚本：scripts/resume_gap_report.py。市场侧：data/jd_final_new.json 中 525 条 RAG 相关岗位，命中率=提到该词的岗位占比。简历侧：简历.docx，证据词人工映射，避免子串误判。")
w("")
w("## 1. 结论")
w("")
w("按市场要求率加权，简历对 RAG 岗技能要求的覆盖度 **%.1f%%**（covered 记 1、partial 记 0.5、missing 记 0）。" % coverage)
w("")
w("一句话：**落地、评测、部署、私有化这些硬活儿你有真实证据；缺的集中在 RAG 工程栈本身——向量库、ES、并发、知识图谱，以及 LLM 微调。**")
w("")
w("## 2. 逐项对照")
w("")
w("| 能力 | 市场提到 | 占比 | 简历 | 判定 | 说明 |")
w("|---|---|---|---|---|---|")
for name, n, rate, verdict, ev, note in sorted(rows_out, key=lambda x: -x[2]):
    w("| %s | %d | %.1f%% | %s | %s | %s |" % (name, n, rate, ev, verdict, note))
w("")
w("判定口径：covered=有可验证证据；partial=沾边但达不到 JD 描述的程度；missing=没有。")
w("")
w("## 3. 按缺口大小排")
w("")
miss = [r for r in rows_out if r[3] == "missing"]
part = [r for r in rows_out if r[3] == "partial"]
w("硬缺口（missing），按市场规模排：")
for name, n, rate, _, _, note in sorted(miss, key=lambda x: -x[2]):
    w("- %s：%.1f%%（%d 条）提到。%s" % (name, rate, n, note))
w("")
w("半缺口（partial）：")
for name, n, rate, _, _, note in sorted(part, key=lambda x: -x[2]):
    w("- %s：%.1f%%。%s" % (name, rate, note))
w("")
w("## 4. 和岗位类型的匹配")
w("")
w("- 你的经验年限 3.5 年，落在市场要求 3-5 年（48.6%）区间内。")
w("- 学历本科及以上占 93%，硕士学历超出要求。")
w("- 工作经历是语音 + 计算机视觉 + AI 应用，投纯 RAG 工程岗时，语音那部分是加分但不对口，面试官会问「为什么转」。")
w("- 地域深圳、南山岗位占 36%，通勤范围内。")
w("")
w("## 5. 补齐代价排序（按天）")
w("")
w("| 缺口 | 补法 | 天数 |")
w("|---|---|---|")
w("| 向量数据库 | 把 numpy 索引换成 Milvus 或 pgvector，跑同口径评测对比 | 2 |")
w("| 高并发 | 服务层多进程 + 缓存 + 压测报告（已在做，但单进程 P95 4 秒不达标） | 2 |")
w("| ES 混合检索 | 加 BM25 on ES 或 PG fulltext，对比现有 rank_bm25 | 1 |")
w("| LLM 微调 | LoRA 微调一个小模型，报告前后指标 | 3 |")
w("| 知识图谱 | GraphRAG 样例：实体抽取 + 图检索 | 3 |")
w("")
w("## 6. 偏差")
w("")
w("- 市场侧是关键词命中，不等于岗位只要求这些。")
w("- 简历侧判定是人工映射，偏保守：JD 里写「熟悉」和简历里「做过」不是同一强度。")
w("- 本表只对 RAG 相关 525 条，不对全部 1535 条。")
w("")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write("\n".join(L))
print("coverage %.1f%%" % coverage)
print("wrote", OUT)
