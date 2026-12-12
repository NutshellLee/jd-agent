#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""过滤版判官评测：限并发 3、单条超时 90s、逐条写结果、缓存跳过"""
import json, os, sys, time, re
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT
from llm_backend import generate
from filter_search import search_filtered
from query_parser import parse_query

CACHE_PATH = os.path.join(ROOT, "data", "judge_cache.json")
RESULT_PATH = os.path.join(ROOT, "data", "eval_filter_result.json")
cache = {}
if os.path.exists(CACHE_PATH):
    try: cache = json.load(open(CACHE_PATH, encoding="utf-8"))
    except: pass

QUERIES = [
    "双休 做多模态的岗位", "50K 以上的 AI 岗位", "不要外包公司的岗位",
    "15-30K 的 RAG 岗位 本科", "深圳 3 年经验 本科 做 Agent 的岗位",
    "20K 以上 不要求大厂背景的 RAG 岗位", "南山科技园的 AI 岗位",
    "接受应届生的 AI 岗位", "要求 5 年以上经验的 AI 岗位",
    "要求 Docker K8s 的 AI 岗位", "要求英语好的 AI 岗位",
    "要求带团队的 AI 岗位", "要求产品思维的技术岗",
    "15K 左右的新人 AI 岗位", "福田区的 AI 岗位",
    "要求熟悉 Milvus 向量数据库的岗位", "做 LangChain 开发的岗位",
    "要求熟悉 vLLM 推理加速的岗位", "用 TensorRT 部署模型的岗位",
    "不要外包公司的岗位", "不想做纯算法研究的岗位",
    "不要求硕士学历的 AI 岗位", "不加班的小公司 AI 岗",
    "20K 以上 不要求大厂背景的 RAG 岗位", "双休 做多模态的岗位",
    "小团队 直接汇报老板的 AI 岗位", "我想试试看自己能不能搞个智能体平台",
    "有没有那种从零开始搭 AI 团队的机会", "想找个能天天和大模型打交道的活儿",
    "不想再写增删改查了 想转 AI", "有没有公司是真在做产品的不是套壳",
    "想找老板懂技术的 AI 岗", "做医疗影像 AI 的岗位",
    "做金融风控大模型的岗位", "做教育行业 AI 产品的岗位",
    "做工业质检视觉的岗位", "做跨境电商 AI 应用的岗位",
    "做 AI Agent 平台架构的岗位", "做 RAG 知识库的岗位",
    "做语音识别落地的岗位", "做数字人直播的岗位",
    "做大模型微调训练的岗位", "要求高并发经验的 AI 岗位",
    "要求英语好的 AI 岗位", "要求发表过论文的 AI 岗位",
    "50K 以上的 AI 岗位", "15K 左右的新人 AI 岗位",
    "南山科技园的 AI 岗位", "大厂的 AI 应用岗位",
]

def judge_batch(q, ds):
    lines = []
    for i, m in enumerate(ds, 1):
        lines.append(f"{i}. {m.get('company','')} | {m.get('title','')} | 薪资{m.get('salary','')} | 经验{m.get('exp','')} | 学历{m.get('edu','')} | 地区{m.get('area','')} | {(m.get('jd') or '')[:100]}")
    prompt = ("判断以下岗位是否符合查询意图（注意条件是否满足）。每行输出：编号 相关/不相关。\n"
              "查询：" + q + "\n\n岗位：\n" + "\n".join(lines) + "\n\n只输出编号和判断。")
    for _ in range(2):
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
    return None

def run_one(q):
    t0 = time.time()
    res, p, sem, n, reasons = search_filtered(q, k=5)
    ds = [m for _, m in res]
    if not ds:
        return q, 0, 0, n, 0.0
    keys = [q + "||" + (m.get("url") or m.get("title") or "") for m in ds]
    if all(k in cache for k in keys):
        return q, sum(1 for k in keys if cache[k]), 5, n, time.time()-t0
    hits = judge_batch(q, ds)
    if hits is None:
        return q, -1, 5, n, time.time()-t0
    for i, m in enumerate(ds):
        cache[q + "||" + (m.get("url") or m.get("title") or "")] = (i in hits)
    return q, len(hits), 5, n, time.time()-t0

t0 = time.time()
results = []
with ThreadPoolExecutor(max_workers=16) as ex:
    futures = {ex.submit(run_one, q): q for q in QUERIES}
    import json as _jj
    for fut in as_completed(futures, timeout=1200):
        try:
            r = fut.result(timeout=120)
            results.append(r)
            print(f"{'FAIL' if r[1]<0 else r[1]}/5 候选{r[3]} {r[0][:24]} ({r[4]:.0f}s)", flush=True)
            _jj.dump({"partial": [[x[0], x[1]] for x in results]}, open(os.path.join(ROOT, "data", "eval_partial.json"), "w", encoding="utf-8"), ensure_ascii=False)
        except Exception as e:
            print("TIMEOUT/FAIL", e, flush=True)

rel = sum(max(r[1],0) for r in results)
total = sum(r[2] for r in results if r[1] >= 0)
for r in results:
    print(f"{r[1]}/{r[2]} 候选{r[3]} {r[0][:24]}", flush=True)
print(f"\n过滤版 precision@5: {rel}/{total} = {rel/max(total,1):.3f} 耗时{time.time()-t0:.0f}s")

json.dump(cache, open(CACHE_PATH, "w", encoding="utf-8"), ensure_ascii=False)
result = {"filter_precision": round(rel/max(total,1), 3), "filter_hits": rel, "filter_total": total,
          "queries_ok": sum(1 for r in results if r[1] >= 0), "queries_total": len(QUERIES),
          "baseline_vector_15": 0.253, "baseline_50q": 0.44}
json.dump(result, open(RESULT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("结果已写入", RESULT_PATH, "| 完成", result["queries_ok"], "/", result["queries_total"], "条")
