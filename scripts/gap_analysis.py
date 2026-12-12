
# -*- coding: utf-8 -*-
import json, sys, io, os, re, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from transformers import AutoTokenizer, AutoModel
import torch
from llm_backend import generate, stats

from config import ROOT, EMBED_KIND
from embedder import encode

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding='utf-8'))
V = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))

def emb(q):
    return encode(q, is_query=True)

def search(q, k=5):
    v = emb(q); s = (v @ V.T)[0]; idx = np.argsort(-s)[:k]
    return [(float(s[i]), docs[i]) for i in idx]

RESUME = (
"3.5 年 AI 应用工程经验。\n"
"学历：计算机科学本科（UT Dallas，GPA 3.583）+ 人工智能硕士（UIC，GPA 3.80）。\n"
"语音：基于 FunASR 封装 ASR 服务（离线/实时/2pass，FastAPI + WebSocket，CPU/GPU Docker），CPU 端 CER 0.099952；"
"自建唤醒数据集 11,055 正样本 / 90,854 负样本，验证集准确率 0.9954；Paraformer 武汉话方言微调；"
"Jetson Orin NX 与算能 SE7 端侧适配 piper-tts、PaddleOCR。\n"
"国产化：算能、寒武纪加速卡部署 ASR/TTS。\n"
"提示词：约 200 条标注用例，智能分拣与关键词提取准确率 93 到 98。\n"
"交付：5 台 AI 数字员工一体机（境外金融 1 台、文旅景区 4 台），现场调优、外设选型、硬件验收。\n"
"评测：效果跟踪（时延、稳定性、准确率），回归测试与异常 case 分析。\n"
)

def parse(t):
    t = t.strip()
    m = re.search(r"\{.*\}", t, re.S)
    try:
        return json.loads(m.group() if m else t)
    except Exception:
        return {"_raw": t[:400]}

def split_requirements(jd):
    p = ("把下面这份岗位描述拆成结构化要求清单。\n"
         "输出 JSON，三个字段：must 是「对求职者的硬性任职要求」数组（不要包含岗位职责描述），"
         "plus 是加分项数组，domain 是行业或业务背景要求数组。\n"
         "只输出 JSON，不要解释。\n\n岗位描述：\n" + jd[:2400])
    return parse(generate(p, temperature=0.1))

def compare_batch(doc, items):
    p = ("下面是求职者简历要点和一批岗位要求。逐条判断求职者是否符合，并说明理由。\n"
         "输出 JSON：{\"match\": [{\"item\": \"...\", \"status\": \"符合/部分符合/不符合\", \"why\": \"...\"}]}\n"
         "只输出 JSON，不要解释，why 控制在 40 字以内。\n\n"
         "岗位：" + doc['company'] + " | " + doc['title'] + "\n"
         "要求：\n" + "\n".join(f"{i+1}. {x}" for i, x in enumerate(items))
         + "\n\n求职者简历要点：\n" + RESUME)
    return parse(generate(p, temperature=0.1))

def compare(doc, req):
    must = req.get('must') or []
    rows = []
    for i in range(0, len(must), 6):
        part = must[i:i+6]
        r = compare_batch(doc, part)
        if 'match' in r:
            rows.extend(r['match'])
        else:
            for x in part:
                rows.append({"item": x, "status": "未判定", "why": "接口输出异常"})
    gap = generate(
        "岗位：" + doc['company'] + " | " + doc['title'] + "\n"
        + "求职者缺口：" + ", ".join(f"{m['item']}({m['status']})" for m in rows if m['status'] != "符合")[:800]
        + "\n\n用一句话指出最大缺口，再用一句话给建议，两行都必须写满、缺一不可。格式：缺口：...\n建议：...", temperature=0.2)
    gap_line = ""
    advice = ""
    g_lines = gap.split("\n")
    for i, line in enumerate(g_lines):
        m1 = re.match(r"\s*缺口[：:]\s*(.*)", line)
        if m1:
            gap_line = m1.group(1).strip()
        m2 = re.match(r"\s*建议[：:]\s*(.*)", line)
        if m2:
            advice = m2.group(1).strip()
            # 模型有时把建议折成多行，后续非格式行拼回来
            j = i + 1
            while j < len(g_lines) and g_lines[j].strip() and not re.match(r"\s*(缺口|建议)[：:]", g_lines[j]):
                advice += g_lines[j].strip()
                j += 1
    return {"match": rows, "gap": gap_line or gap[:120], "advice": advice}

Q = sys.argv[1] if len(sys.argv) > 1 else "我想找能自己搭 Agent 平台的岗位，学历不是重点"
K = int(sys.argv[2]) if len(sys.argv) > 2 else 3
hits = search(Q, K)
out = []
print("查询:", Q)
for s, d in hits:
    print("=" * 52)
    print(f"{s:.3f}  {d['company']} | {d['title']} | {d.get('salary','')}")
    t0 = time.time(); req = split_requirements(d.get('jd') or ''); t1 = time.time()
    cmp = compare(d, req); t2 = time.time()
    print(f"拆解 {t1-t0:.1f}s | 比对 {t2-t1:.1f}s")
    print("必须项:", len(req.get('must') or []), "条")
    for x in (req.get('must') or [])[:8]:
        print("   -", x)
    if 'match' in cmp:
        for m in cmp['match']:
            print(f"  [{m.get('status')}] {m.get('item')} - {str(m.get('why',''))[:60]}")
        print("最大缺口:", cmp.get('gap'))
        print("建议:", cmp.get('advice'))
    else:
        print("解析失败:", str(cmp)[:200])
    out.append({"score": round(s,3), "company": d['company'], "title": d['title'],
                "salary": d.get('salary',''), "req": req, "cmp": cmp})

json.dump(out, open(os.path.join(ROOT, "data", "gap_demo.json"), "w", encoding='utf-8'), ensure_ascii=False, indent=1)
print("\n[API 用量]", stats())
