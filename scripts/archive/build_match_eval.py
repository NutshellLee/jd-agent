# -*- coding: utf-8 -*-
"""匹配度评测：生成 20 条真实问法的候选表，供人工按 0/1/2 打分。
输出：D:\\Study\\匹配度评测标注表-20261210.md
"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from filter_search import search_filtered
from rerank import rerank

QUERIES = [
 "深圳有哪些适合 3 年经验的 Agent 应用开发岗？",
 "我做过语音和 RAG，能投哪些大模型应用岗？",
 "25 到 40K 的智能体开发岗有哪些？",
 "要求 MCP 或 Function Calling 的岗位",
 "南山区做 Agent 的公司有哪些？",
 "想转 Agent 方向，哪些岗位对经验要求宽松？",
 "需要 LangGraph 或工作流编排的岗位",
 "要求懂评测的大模型应用岗",
 "深圳做企业级 AI 应用的岗位",
 "3-5 年经验、本科、能投的大模型岗",
 "做知识库问答系统的岗位",
 "需要私有化部署经验的 AI 岗",
 "25K 以上、不要求 5 年经验的智能体岗",
 "做客服智能体的岗位",
 "需要 RAG 检索优化的岗位",
 "深圳有哪些 AI 应用工程师岗位，3 年多能投的",
 "要求 Python 的 Agent 岗",
 "需要多轮对话或记忆相关经验的岗位",
 "做智能体工具调用的岗位",
 "薪资 20 到 35K 的 AI 应用岗",
]

rows_all = []
t0 = time.time()
for qi, q in enumerate(QUERIES, 1):
    try:
        res, p, sem, n, reasons = search_filtered(q, 10)
    except Exception as e:
        print("query fail:", q, e); continue
    cands = [m for _, m in res][:10]
    base = [m for m in cands]
    try:
        rk = rerank(q, cands, k=len(cands), top_n=len(cands)) if cands else []
    except Exception:
        rk = cands
    rk_order = {id(m): i for i, m in enumerate(rk)}
    rows_all.append({"q": q, "base": base, "rk": rk, "rk_order": rk_order})
print("生成 %d 组候选，用时 %.1fs" % (len(rows_all), time.time() - t0))

L = []
L.append("# 匹配度评测标注表（2026-12-10）")
L.append("")
L.append("目标：评「岗位对求职者的可投程度」，用 0/1/2 打分，最后算 NDCG@5，比较「无 rerank」和「有 rerank」两种排序。")
L.append("")
L.append("## 打分标准（按顺序判断，命中即停）")
L.append("")
L.append("**2 分 = 可直接投**，同时满足：")
L.append("- 方向：Agent 应用 / RAG 应用 / 大模型应用（含智能体、知识库、AI 应用开发）")
L.append("- 经验：1-3 年、3-5 年、或经验不限（3.5 年落得进去）")
L.append("- 学历：本科及以上可投（硕士符合）")
L.append("- 地点：深圳（或远程）")
L.append("")
L.append("**1 分 = 部分匹配**，方向对但有一项硬伤：")
L.append("- 经验要 5-10 年；或要求 Java/Go 主导；或偏算法研究/训练岗；或地点在外地；或明显是专家/架构师级别")
L.append("")
L.append("**0 分 = 不匹配**：")
L.append("- 方向不符（纯视觉/图像、纯语音算法、产品经理、销售、外包驻场、测试、运维）")
L.append("- 经验差距 5 年以上（如要 10 年以上）")
L.append("- 在校/应届、实习、讲师")
L.append("")
L.append("## 怎么标")
L.append("")
L.append("每组 10 个候选，各打一个 0/1/2。只按上面标准判断，不看它在第几位。")
L.append("标注时不要看「两种排序」列，先独立打分，打完再对照。")
L.append("")
L.append("## 标注表")
L.append("")
for gi, g in enumerate(rows_all, 1):
    L.append("### Q%d %s" % (gi, g["q"]))
    L.append("")
    L.append("| 候选 | 公司 | 岗位 | 薪资 | 经验 | 无rerank位次 | 有rerank位次 | 打分 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for ci, m in enumerate(g["base"], 1):
        pos_rk = g["rk_order"].get(id(m))
        pos_rk = (pos_rk + 1) if pos_rk is not None else "—"
        L.append("| %d | %s | %s | %s | %s | %d | %s |  |" % (
            ci, (m.get("company") or "")[:14], (m.get("title") or "")[:26],
            m.get("salary") or "面议", m.get("exp") or "—", ci, pos_rk))
    L.append("")

out = r"D:\Study\匹配度评测标注表-20261210.md"
open(out, "w", encoding="utf-8").write("\n".join(L))
print("written", out, "| 组数:", len(rows_all), "| 待标格子:", sum(len(g["base"]) for g in rows_all))
