#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""环境自检：依赖、模型、数据、索引四项，缺哪项报哪项。"""
import importlib, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True

def check(label, fn):
    global ok
    try:
        detail = fn()
        print("[ok]   %-12s %s" % (label, detail))
    except Exception as e:
        ok = False
        print("[fail] %-12s %s" % (label, e))

def deps():
    names = ["numpy", "jieba", "rank_bm25", "torch", "transformers", "rich", "prompt_toolkit"]
    bad = []
    for n in names:
        try:
            importlib.import_module(n)
        except Exception:
            bad.append(n)
    if bad:
        raise RuntimeError("缺依赖: " + ", ".join(bad) + "（pip install -r requirements.txt）")
    return "%d 个依赖已安装" % len(names)

def models():
    items = [("Qwen3-Embedding-0.6B", "models--Qwen--Qwen3-Embedding-0.6B"),
             ("bge-reranker-v2-m3", "models--BAAI--bge-reranker-v2-m3")]
    missing = []
    for name, dirname in items:
        snaps = os.path.join(ROOT, "models", dirname, "snapshots")
        if not os.path.isdir(snaps) or not any(os.listdir(os.path.join(snaps, s)) for s in os.listdir(snaps)):
            missing.append(name)
    if missing:
        raise RuntimeError("缺模型: " + ", ".join(missing) + "（python scripts/fetch_models.py）")
    return "Qwen + reranker 已就绪"

def data():
    p = os.path.join(ROOT, "data", "jd_final_new.json")
    if not os.path.exists(p):
        raise RuntimeError("缺 data/jd_final_new.json（从备份恢复 data/）")
    import json
    n = len(json.load(open(p, encoding="utf-8")))
    return "%d 条 JD" % n

def index():
    files = ["jd_emb_qwen.npy", "chunks_emb_qwen.npy"]
    missing = [f for f in files if not os.path.exists(os.path.join(ROOT, "index", f))]
    if missing:
        raise RuntimeError("缺索引: " + ", ".join(missing) + "（从备份恢复 index/）")
    return "向量索引已就绪"

check("依赖", deps)
check("模型", models)
check("数据", data)
check("索引", index)

def index_consistency():
    import json
    jobs = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))
    docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
    job_urls = {j.get("url") for j in jobs if j.get("url")}
    doc_urls = {d.get("url") or d.get("job_id") for d in docs}
    missing = [u for u in job_urls if u not in doc_urls]
    extra = [u for u in doc_urls if u and u not in job_urls]
    if missing:
        raise RuntimeError("索引缺 %d 条岗位（先重建索引）" % len(missing))
    return "%d 条岗位 / %d 条索引，无缺失（多出 %d 条）" % (len(job_urls), len(doc_urls), len(extra))

check("索引一致性", index_consistency)
print("\n环境检查:", "通过" if ok else "未通过")
sys.exit(0 if ok else 1)
