# -*- coding: utf-8 -*-
"""§十五.2 开放题留出集：30 道，必须绕过 stat_router 的规则路由"""
import json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from stat_router import try_answer

QS = [
 # 检索类 10
 "深圳做 RAG 的公司里，哪些岗位不要求算法背景？",
 "我想找能用到语音经验的大模型应用岗，怎么筛？",
 "25K 以上的 Agent 岗，哪些对学历要求宽松？",
 "南山区做企业服务的 AI 公司，招什么样的岗位？",
 "既要求 RAG 又要求部署经验的岗位，有什么特点？",
 "哪些公司同时在做语音和智能体？",
 "要求 MCP 的岗位主要分布在哪个区？",
 "薪资 30K 以上、经验 3-5 年的智能体岗，工作内容差别大吗？",
 "做知识库问答的公司，除了 RAG 还要求什么？",
 "如果只看 1-3 年经验的 AI 应用岗，能看出什么趋势？",
 # 差距类 10
 "我做语音的，转 Agent 应用岗最缺什么？",
 "3.5 年经验、硕士，投大模型应用岗还差哪些能力？",
 "简历里没有 MCP 经历，会影响哪类岗位的投递？",
 "从语音工程转 RAG 应用，需要补的前两件事是什么？",
 "我的项目偏 ToB 交付，投互联网大厂的 AI 岗有没有劣势？",
 "简历里评测经验能打多少，够不够 Agent 岗的要求？",
 "如果没有多智能体经验，哪些岗位基本投不了？",
 "学历是港硕，投算法岗和应用岗哪个更合适？",
 "我做的 RAG 项目规模小，面试会被怎么质疑？",
 "想做 AI 应用架构师，现在这个阶段差什么？",
 # 简历类 10
 "简历里怎么描述 5 台一体机落地这件事更有说服力？",
 "SenseVoice 微调 CER 从 10.51 到 2.95，写简历时该怎么表述？",
 "项目里用 RRF 做三路召回，简历上怎么写才不显得堆技术？",
 "简历写了 3.5 年经验，但有两段工作不满一年，怎么处理？",
 "要不要把开源 FunASR 服务写进简历，它的价值在哪？",
 "jd-agent 这个项目，简历上该突出评测还是工程？",
 "简历里缺大厂经历，怎么把 ToB 交付讲成优势？",
 "同一份简历投 Agent 岗和 RAG 岗，哪些地方要改？",
 "把 5 道自测题写进面试准备，应该怎么练？",
 "如果面试官问项目里哪部分不是你写的，怎么答？",
]

routed = [q for q in QS if try_answer(q)]
print("共 %d 题，被规则路由秒答的 %d 道" % (len(QS), len(routed)))
for q in routed: print("  路由命中:", q[:40])
ok = [q for q in QS if q not in routed]
out = {"meta": {"created": "2026-12-10", "purpose": "§十五.2 开放题留出集，30 题，要求不被 stat_router 命中"},
       "questions": [{"id": "open%02d" % (i + 1), "type": t, "q": q}
                     for i, (t, q) in enumerate([(x, y) for x in ("retrieval",) * 0 for y in []])]}
qs = []
cats = ["检索"] * 10 + ["差距"] * 10 + ["简历"] * 10
for i, (c, q) in enumerate(zip(cats, QS), 1):
    qs.append({"id": "open%02d" % i, "type": c, "q": q, "routed": q in routed})
json.dump({"meta": {"created": "2026-12-10"}, "questions": qs},
          open(os.path.join(ROOT, "data", "open_eval_30.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved data/open_eval_30.json ；未被路由命中 %d 道" % (len(QS) - len(routed)))
