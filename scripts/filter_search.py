#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""过滤检索：先按条件筛候选，再在候选内做向量检索"""
import json, os, re, sys
import warnings
warnings.filterwarnings("ignore", message=".*pkg_resources.*")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from config import ROOT, EMBED_KIND
from embedder import encode
from query_parser import parse_query, DISTRICTS
from query_expand import expand, hard_groups

docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
_fields_path = os.path.join(ROOT, "data", "jd_fields.json")
FIELDS = json.load(open(_fields_path, encoding="utf-8")) if os.path.exists(_fields_path) else {}
meta = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))
V = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if EMBED_KIND == "qwen" else "jd_emb_bge.npy"))
meta_by_url = {m.get("url"): m for m in meta}

_BM25 = None
_CHUNKS = None
_CV = None
_CHUNK_JOB = None

def _bm25():
    global _BM25
    if _BM25 is None:
        import jieba
        import logging as _logging
        jieba.setLogLevel(_logging.ERROR)
        from rank_bm25 import BM25Okapi
        texts = [(d.get("company", "") + " " + d.get("title", "") + " " + (d.get("jd") or "")) for d in docs]
        _BM25 = BM25Okapi([list(jieba.cut_for_search(x)) for x in texts])
    return _BM25

def _chunk_index():
    global _CHUNKS, _CV, _CHUNK_JOB
    if _CHUNKS is None:
        fp = os.path.join(ROOT, "data", "chunks.json")
        ep = os.path.join(ROOT, "index", "chunks_emb_qwen.npy" if EMBED_KIND == "qwen" else "chunks_emb_bge.npy")
        if os.path.exists(fp) and os.path.exists(ep):
            _CHUNKS = json.load(open(fp, encoding="utf-8"))
            _CV = np.load(ep)
            url2g = {d.get("url"): i for i, d in enumerate(docs)}
            _CHUNK_JOB = [url2g.get(c.get("job_id"), -1) for c in _CHUNKS]
        else:
            _CHUNKS, _CV, _CHUNK_JOB = [], None, []
    return _CHUNKS, _CV, _CHUNK_JOB

def _hybrid_order(idxs, k, qv):
    """稠密 + BM25 + chunk 三路 RRF；返回 idxs 内的局部下标。"""
    comps = [(qv @ V[idxs].T)[0]]
    if os.environ.get("JD_NO_BM25", "0") != "1":
        try:
            import jieba
            bm = _bm25().get_scores(list(jieba.cut_for_search(_hybrid_order.query)))
            comps.append(np.array([bm[i] for i in idxs]))
        except Exception:
            pass
    try:
        chunks, cv, job2g = _chunk_index()
        if chunks and cv is not None:
            row = (qv @ cv.T)[0]
            loc = {g: j for j, g in enumerate(idxs)}
            best = np.full(len(idxs), -1.0)
            for ci in range(len(chunks)):
                j = loc.get(job2g[ci], -1)
                if j >= 0 and row[ci] > best[j]:
                    best[j] = row[ci]
            comps.append(best)
    except Exception:
        pass
    score = np.zeros(len(idxs))
    for v in comps:
        order = np.argsort(-v)
        rank = np.empty(len(v))
        rank[order] = np.arange(len(v))
        score += 1.0 / (60.0 + rank)
    return np.argsort(-score)[:k]

_comp_path = os.path.join(ROOT, "data", "companies_final.json")
COMPANIES = {}
if os.path.exists(_comp_path):
    for c in json.load(open(_comp_path, encoding="utf-8")):
        COMPANIES[c.get("name") or ""] = c
SMALL_SIZES = {"0-20人", "20-99人"}
EARLY_STAGE = {"未融资", "天使轮", "A轮"}
WELFARE_SYN = {"不加班": ["不加班", "双休", "弹性工作", "作息"], "双休": ["双休", "不加班"]}
BIG_SIZE = "10000人以上"

BIG_TECH = ["腾讯", "阿里", "字节", "百度", "美团", "京东", "快手", "拼多多", "网易", "华为",
            "微软", "Google", "小米", "滴滴", "Shein", "SHEIN", "大疆", "OPPO", "vivo"]
SOE = ["中国", "国家", "银行", "电信", "移动", "联通", "电网", "中电", "中核", "中船", "中航"]

def parse_salary(s):
    m = re.match(r"(\d+)-(\d+)K", str(s or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)

def parse_exp_years(s):
    s = str(s or "")
    if "不限" in s or "经验不限" in s:
        return (0, 99)
    if "应届" in s or "在校" in s:
        return (0, 2)
    m = re.search(r"(\d+)\s*-\s*(\d+)\s*年", s)
    if m: return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d+)\s*年\s*以内", s)
    if m: return (0, int(m.group(1)))
    m = re.search(r"(\d+)\s*年以上", s)
    if m: return (int(m.group(1)), 99)
    return (None, None)

def strip_conditions(q, p):
    sem = q
    if p.get("area"): sem = sem.replace(p["area"], "")
    for w in p.get("welfare", []): sem = sem.replace(w, "")
    for ex in p.get("exclude", []): sem = sem.replace(ex, "")
    sem = re.sub(r"\d+\s*[Kk]\s*(以上|以下)", "", sem)
    sem = re.sub(r"\d+\s*[-到]\s*\d+\s*[Kk]", "", sem)
    for e in ["博士", "硕士", "本科", "大专", "专科"]: sem = sem.replace(e, "")
    sem = re.sub(r"\d+\s*年\s*(以上|经验)?", "", sem)
    sem = re.sub(r"[，,。；;]\s*", " ", sem).strip()
    return sem or q

TECH_KW = ["Milvus", "RAG", "LangChain", "LangGraph", "vLLM", "TensorRT", "Docker", "K8s",
           "Kubernetes", "向量数据库", "多模态", "医疗影像", "金融风控", "工业质检",
           "跨境电商", "数字人", "论文", "语音识别", "微调", "Agent"]
KW_ALIAS = {"向量数据库": ["milvus", "faiss", "qdrant", "weaviate", "pgvector", "向量数据库", "向量检索", "chroma", "elasticsearch", "milvus"],
            "Milvus": ["milvus"],
            "LangChain": ["langchain"],
            "LangGraph": ["langgraph"],
            "vLLM": ["vllm"],
            "TensorRT": ["tensorrt", "trt"],
            "RAG": ["rag", "检索增强", "知识库", "检索问答"],
            "Agent": ["agent", "智能体"],
            "K8s": ["k8s", "kubernetes"],
            "Docker": ["docker", "容器"],
            "微调": ["微调", "finetune", "fine-tune", "lora"],
            "论文": ["论文", "paper", "发表"],
            "医疗影像": ["医疗", "影像", "ct", "mri", "医学"],
            "金融风控": ["风控", "金融", "信贷", "反欺诈"],
            "工业质检": ["质检", "工业", "缺陷检测"],
            "跨境电商": ["跨境", "电商", "出海"],
            "数字人": ["数字人", "虚拟人", "avatar"],
            "语音识别": ["语音识别", "asr", "语音转写"],
            "多模态": ["多模态", "multimodal", "vlm"],}
def want_kw(q):
    return [k for k in TECH_KW if k in q]
def _kw_hit(m, kws):
    low = ((m.get("jd") or "") + " " + (m.get("title") or "")).lower()
    for kw in kws:
        if not any(a in low for a in KW_ALIAS.get(kw, [kw.lower()])):
            return False
    return True

def search_filtered(q, k=5):
    p = parse_query(q)
    if os.environ.get("JD_LLM_PARSE", "1") == "1" and any(w in q for w in ("不要求", "不要", "不想", "没有", "别看", "别推")):
        try:
            import query_plan as _qp
            _pl = _qp.parse_llm(q)
            if _pl.get("exclude"):
                p["exclude"] = list(p.get("exclude") or []) + _pl["exclude"]
        except Exception:
            pass
    # 软性能力词：直接查字段
    SOFT_WORDS = ["产品思维", "沟通", "英语", "带团队", "抗压", "主动", "学习能力", "逻辑思维"]
    p["soft"] = [w for w in SOFT_WORDS if w in q]
    p["soft_groups"] = hard_groups(q)
    sem = strip_conditions(q, p)
    extra = expand(q) if os.environ.get("JD_NO_EXPAND", "0") != "1" else []
    if extra:
        sem = (sem + " " + " ".join(extra)).strip()
    mask, reasons = [], {}
    mask_nokw = []
    KWS = want_kw(q)
    for d in docs:
        m = meta_by_url.get(d.get("url"), {})
        txt = ((m.get("jd") or "") + " " + (m.get("title") or "") + " " + (m.get("area") or ""))
        ok = True
        if p.get("area"):
            from query_parser import NEARBY
            area_field = m.get("area") or ""
            wanted = NEARBY.get(p["area"], [p["area"]]) if p.get("area_nearby") else [p["area"]]
            hit_area = any(w in area_field for w in wanted) if area_field else (p["area"] in txt)
            if not hit_area:
                ok = False; reasons["area"] = reasons.get("area", 0) + 1
        if ok and "技术岗" in q:
            if any(w in str(m.get("title") or "") for w in ["产品经理", "产品总监", "产品专家", "产品负责人"]):
                ok = False; reasons["tech_title"] = reasons.get("tech_title", 0) + 1
        comp = COMPANIES.get(str(m.get("company") or "")) or {}
        size = str(comp.get("size") or "")
        fin = str(comp.get("financing") or "")
        if ok and ("创业公司" in q or "初创" in q):
            if fin not in EARLY_STAGE:
                ok = False; reasons["financing"] = reasons.get("financing", 0) + 1
        if ok and "应届" in q:
            exp_v = str(m.get("exp") or "")
            if ("应届" not in exp_v and "在校" not in exp_v and "不限" not in exp_v):
                ok = False; reasons["fresh_grad"] = reasons.get("fresh_grad", 0) + 1
        if ok and ("小团队" in q or "小公司" in q):
            if size not in SMALL_SIZES:
                ok = False; reasons["small_size"] = reasons.get("small_size", 0) + 1
        if ok and ("大厂" in q or "一线互联网" in q):
            if not (size == BIG_SIZE or any(w in str(m.get("company") or "") for w in BIG_TECH)):
                ok = False; reasons["bigtech"] = reasons.get("bigtech", 0) + 1
        if ok and ("国企" in q or "央企" in q):
            jd0 = m.get("jd") or ""
            if not (any(w in str(m.get("company") or "") for w in SOE) or "国企" in jd0 or "央企" in jd0):
                ok = False; reasons["soe"] = reasons.get("soe", 0) + 1
        if ok and p.get("salary_min"):
            lo, hi = parse_salary(m.get("salary"))
            if lo is None or lo < p["salary_min"]:
                ok = False; reasons["salary"] = reasons.get("salary", 0) + 1
        if ok and p.get("salary_max"):
            lo, hi = parse_salary(m.get("salary"))
            if hi is None or hi > p["salary_max"]:
                ok = False; reasons["salary"] = reasons.get("salary", 0) + 1
        if ok and p.get("exp_min"):
            lo, hi = parse_exp_years(m.get("exp"))
            if lo is None:
                ok = False
            elif p.get("exp_mode") == "required":
                # "要求 X 年以上"：岗位下限必须 >= X
                if lo < p["exp_min"]:
                    ok = False
            else:
                # "X 年经验"（用户条件）：岗位范围要能接受 X
                if not (lo <= p["exp_min"] <= hi):
                    ok = False
            if not ok: reasons["exp"] = reasons.get("exp", 0) + 1
        if ok and p.get("edu"):
            if p["edu"] not in (m.get("edu") or ""):
                ok = False; reasons["edu"] = reasons.get("edu", 0) + 1
        if ok and p.get("welfare"):
            f = FIELDS.get(m.get("url"), {})
            jd = m.get("jd") or ""
            for w in p["welfare"]:
                # 字段或正文任一命中即可；同义表述也算
                terms = WELFARE_SYN.get(w, [w])
                fw = f.get("welfare") or []
                if not any(t in fw or t in jd for t in terms):
                    ok = False; break
            if not ok: reasons["welfare"] = reasons.get("welfare", 0) + 1
        if ok and p.get("soft_groups") and os.environ.get("JD_SOFT_HARD", "0") == "1":
            f = FIELDS.get(m.get("url"), {})
            jd = m.get("jd") or ""
            fsoft = f.get("soft") or []
            for group in p["soft_groups"]:
                if not any(w in jd or w in fsoft for w in group):
                    ok = False; break
            if not ok: reasons["soft"] = reasons.get("soft", 0) + 1
        if ok and p.get("exclude"):
            t2 = (m.get("jd") or "") + (m.get("title") or "")
            for ex in p["exclude"]:
                if ex in t2:
                    ok = False; break
            if not ok: reasons["exclude"] = reasons.get("exclude", 0) + 1
        kw_ok = _kw_hit(m, KWS) if KWS else True
        if not kw_ok:
            reasons["keyword"] = reasons.get("keyword", 0) + 1
        mask_nokw.append(ok)
        mask.append(ok and kw_ok)
    idxs = [i for i, ok in enumerate(mask) if ok]
    if not idxs and KWS:
        idxs = [i for i, ok in enumerate(mask_nokw) if ok]
        reasons["kw_fallback"] = 1
    if not idxs:
        return [], p, sem, 0, reasons
    qv = encode(sem, is_query=True)
    scores = qv @ V[idxs].T
    if os.environ.get("JD_HYBRID", "1") == "1":
        try:
            _hybrid_order.query = sem
            order = _hybrid_order(idxs, k, qv)
        except Exception:
            order = np.argsort(-scores[0])[:k]
    else:
        order = np.argsort(-scores[0])[:k]
    res = []
    for o in order:
        i = idxs[o]
        d = docs[i]
        m = meta_by_url.get(d.get("url"), {})
        res.append((float(scores[0][o]), m))
    if p.get("soft_groups") and len(res) > 1:
        hits = []
        for rank, (sc, m) in enumerate(res):
            blob = (m.get("jd") or "") + (m.get("title") or "")
            h = any(any(w in blob for w in g) for g in p["soft_groups"])
            hits.append((0 if h else 1, rank, sc, m))
        hits.sort()
        res = [(sc, m) for _, _, sc, m in hits]
    return res, p, sem, len(idxs), reasons

if __name__ == "__main__":
    tests = [
        "双休 做多模态的岗位",
        "50K 以上的 AI 岗位",
        "不要外包公司的岗位",
        "15-30K 的 RAG 岗位 本科",
    ]
    for q in tests:
        res, p, sem, n, reasons = search_filtered(q)
        print(f"\n查询: {q}")
        print(f"条件: {json.dumps(p, ensure_ascii=False)} | 语义部分: {sem} | 候选: {n} | 过滤原因: {reasons}")
        for s, m in res[:3]:
            print(f"  {s:.3f} {m.get('company','')} | {m.get('title','')} | {m.get('salary','')}")
