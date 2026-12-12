
# -*- coding: utf-8 -*-
import json, sys, io, re
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import os
from config import ROOT
data = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding='utf-8'))
print("样本:", len(data), "条 |", len(set(x['company'] for x in data)), "家公司")

CAP = {
 'Agent/智能体开发': r'Agent|智能体|智能代理|多智能体',
 'RAG/知识库/检索': r'RAG|检索增强|知识库|向量检索|向量库|embedding',
 '工具调用/FunctionCall': r'工具调用|Function\s*Call|function\s*calling|Tool\s*Call|Skills?',
 'Prompt/上下文工程': r'提示词|Prompt|prompt|上下文工程|上下文管理',
 '评测/Eval': r'评测|评估体系|badcase|benchmark|Benchmark|RAGAS|回归测试',
 '模型部署/推理优化': r'模型部署|推理优化|推理加速|vLLM|TensorRT|量化|部署交付',
 '微调/训练': r'微调|LoRA|SFT|后训练|训练框架|强化学习',
 '多模态/视觉': r'多模态|视觉语言|VLM|图像|视频|OCR',
 '语音/ASR/TTS': r'语音|ASR|TTS|唤醒|音频',
 'MCP': r'MCP',
 'LangChain/LangGraph': r'LangChain|LangGraph|langchain|langgraph',
 'Dify/Coze等平台': r'Dify|Coze|扣子|n8n|RAGFlow|FastGPT',
 '记忆/多轮对话': r'记忆|多轮对话|会话管理|对话状态',
 '数据/爬虫/SQL': r'爬虫|数据清洗|数据标注|SQL|数据管道',
 '前端/全栈': r'前端|React|Vue|TypeScript|全栈',
 '工程化/高并发': r'高并发|分布式|微服务|性能优化|工程化',
 '从0到1/上线': r'0-1|0到1|从零|上线|生产环境|落地',
 '私有化/信创': r'私有化|本地部署|一体机|信创|国产化',
 '大模型基础/算法': r'大模型算法|LLM算法|预训练|Transformer|深度学习',
 'GitHub/开源': r'GitHub|开源项目|开源社区',
}
print(f"\n=== 能力要求（含该词的公司家数，{len(data)} 条）===")
rows = []
for k, pat in CAP.items():
    r = re.compile(pat, re.I)
    n = sum(1 for x in data if r.search((x.get('title') or '') + ' ' + (x.get('jd') or '')))
    rows.append((n, k))
for n, k in sorted(rows, reverse=True):
    print(f"{n:4d}  {round(n/len(data)*100):3d}%  {k}")

EXP = Counter()
for x in data:
    t = ' '.join(x.get('tags') or []) + ' ' + (x.get('title') or '')
    m = re.search(r'(\d+)-(\d+)年', t)
    if m: EXP[m.group(0)] += 1
    elif '经验不限' in t: EXP['经验不限'] += 1
print("\n=== 经验要求 top8 ===")
for k, v in EXP.most_common(8):
    print(f"  {v:4d}  {k}")

EDU = Counter()
for x in data:
    t = ' '.join(x.get('tags') or []) + ' ' + (x.get('jd') or '')
    for e in ['本科','硕士','博士','大专','学历不限']:
        if e in t: EDU[e] += 1
print("\n=== 学历要求（含该词，可重复）===")
for k, v in EDU.most_common():
    print(f"  {v:4d}  {k}")


# === 薪资分布（2026-11-26 补充，数据来自详情页直读）===
import re as _re
lows, his = [], []
for x in data:
    s = x.get('salary') or ''
    m = _re.match(r"(\d+)-(\d+)K", s)
    if m:
        lows.append(int(m.group(1))); his.append(int(m.group(2)))
print("\n=== 薪资分布（有数据的 %d 条）===" % len(lows))
if lows:
    lows.sort(); his.sort()
    print(f"  下限: 最小 {lows[0]}K, 中位 {lows[len(lows)//2]}K, 最大 {lows[-1]}K")
    print(f"  上限: 中位 {his[len(his)//2]}K")
    buckets = {'<10K':0,'10-15K':0,'15-20K':0,'20-30K':0,'30-50K':0,'>=50K':0}
    for v in lows:
        if v < 10: buckets['<10K'] += 1
        elif v < 15: buckets['10-15K'] += 1
        elif v < 20: buckets['15-20K'] += 1
        elif v < 30: buckets['20-30K'] += 1
        elif v < 50: buckets['30-50K'] += 1
        else: buckets['>=50K'] += 1
    for k, v in buckets.items():
        print(f"  {k:>8}: {v:3d} 条 ({v/len(lows)*100:.0f}%)")
