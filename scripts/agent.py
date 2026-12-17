#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent 循环：工具调用 + trace + 每步时延（阶段 2）"""
import json, os, sys, time, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from llm_backend import generate

from config import ROOT
MAX_STEPS = 8

TOOLS = {
    "search_jobs": "检索岗位。参数 query: 一句描述; k: 返回条数(默认5)",
    "market_stats": "市场统计（全库）。参数 field: salary|skills|edu|area|exp|all；keyword: 单个关键词的全库命中数；keywords: 多个关键词的并集去重计数（如 [\"Agent\",\"智能体\"]，问答里的「A 或 B」用这个）；salary_exact: 精确匹配薪资字段的数量（如 20-40K）；filters: 可选精确过滤，如 {\"edu\":\"硕士\",\"area\":\"南山区\",\"salary_min\":50}；field=salary 会返回 salary_low（下限，含 min_job/max_job 具体岗位）和 salary_high（上限，含 max_job）两组统计",
    "gap_analysis": "分析简历与岗位的差距。参数 query: 岗位描述；返回 matches/gaps/advice 结构",
    "parse_resume": "解析简历文件。参数 path: 文件路径",
    "recommend_jobs": "根据简历推荐岗位。参数 resume: 简历全文（会自动注入），top: 返回条数",
}

_fs_mod = None
def _filter_mod():
    global _fs_mod
    if _fs_mod is None:
        import filter_search
        _fs_mod = filter_search
    return _fs_mod

def tool_search_jobs(query, k=5):
    t0 = time.time()
    fs_mod = _filter_mod()
    res, p, sem, n, reasons = fs_mod.search_filtered(str(query), 20)
    retried = False
    relax_note = ""
    if n < 3:
        # 多步检索第一步：条件太严导致候选不足，放宽条件重查
        res2, p2, sem2, n2, r2 = fs_mod.search_filtered(sem or str(query), int(k))
        if n2 > n:
            res, p, sem, n, reasons = res2, p2, sem2, n2, r2
            retried = True
            relax_note = "原条件候选不足，已放宽条件重查"
    exact = []
    try:
        qtext = str(query)
        exact = [j for j in json.load(open(ROOT + "/data/jd_final_new.json", encoding="utf-8"))
                 if str(j.get("company") or "") and str(j["company"]) in qtext]
    except Exception:
        exact = []
    cands = exact + [m for _, m in res]
    if exact:
        seen = set()
        uniq = []
        for m in cands:
            key = m.get("url") or (m.get("company"), m.get("title"))
            if key in seen:
                continue
            seen.add(key)
            uniq.append(m)
        cands = uniq
    try:
        if os.environ.get("JD_RERANK", "1") == "1":
            from rerank import rerank
            ranked = rerank(str(query), cands, k=int(k))
        else:
            ranked = cands[:int(k)]
    except Exception:
        ranked = cands[:int(k)]
    if exact:
        def _key(m):
            return m.get("url") or (m.get("company"), m.get("title"))
        exact_keys = {_key(m) for m in exact}
        head = exact[:int(k)]
        rest = [m for m in ranked if _key(m) not in exact_keys]
        ranked = (head + rest)[:int(k)]
    jobs = []
    for m in ranked:
        jobs.append({"company": m.get("company"), "title": m.get("title"),
                     "salary": m.get("salary"), "exp": m.get("exp"), "edu": m.get("edu"),
                     "area": m.get("area"), "snippet": (m.get("jd") or "")})
    out = {"jobs": jobs, "candidates": n, "exact_company_hits": len(exact), "semantic_part": sem,
           "filters": {k2: v for k2, v in p.items() if v and k2 != "keyword"},
           "relaxed_retry": retried, "retry_note": relax_note,
           "elapsed_ms": round((time.time()-t0)*1000, 1)}
    if n == 0:
        out["note"] = "条件过滤后无候选，建议放宽条件或去掉部分过滤项"
    return out

def _match_filters(j, filters):
    for k, v in (filters or {}).items():
        if k == "area":
            if str(v) not in str(j.get("area") or ""):
                return False
        elif k in ("edu", "exp"):
            if str(j.get(k) or "") != str(v):
                return False
        elif k.endswith("_not"):
            if str(j.get(k[:-4]) or "") == str(v):
                return False
        elif k in ("salary_min", "salary_max"):
            m = re.match(r"(\d+)-(\d+)K", str(j.get("salary") or ""))
            if not m:
                return False
            lo, hi = int(m.group(1)), int(m.group(2))
            if k == "salary_min" and lo < int(v):
                return False
            if k == "salary_max" and hi < int(v):
                return False
        else:
            return False
    return True


_SYNONYMS = {"脑机接口": ["BCI"]}


def _expand_terms(terms):
    out = set()
    for t in terms:
        out.add(t)
        for s in _SYNONYMS.get(t, []):
            out.add(s)
    return [t for t in out if t]


def tool_market_stats(field="all", filters=None, keyword=None, keywords=None, salary_exact=None):
    t0 = time.time()
    all_jobs = json.load(open(ROOT + "/data/jd_final_new.json", encoding="utf-8"))
    jobs = [j for j in all_jobs if _match_filters(j, filters)]
    out = {"count": len(jobs), "total": len(all_jobs)}
    if filters:
        out["filters"] = filters
    if keyword:
        term = str(keyword).strip()
        terms = _expand_terms([term]) if term else []
        pat = "|".join(re.escape(t) for t in terms) if terms else ""
        hit = sum(1 for j in jobs if pat and re.search(pat, str(j.get("jd") or ""), re.I))
        out["keyword"] = {"term": term, "count": hit}
    if keywords:
        raw = keywords if isinstance(keywords, list) else [keywords]
        terms = _expand_terms([str(x).strip() for x in raw if str(x).strip()])
        pat = "|".join(re.escape(t) for t in terms) if terms else ""
        hit = sum(1 for j in jobs if pat and re.search(pat, str(j.get("jd") or ""), re.I))
        per = {t: sum(1 for j in jobs if re.search(re.escape(t), str(j.get("jd") or ""), re.I)) for t in terms}
        out["keywords_any"] = {"terms": terms, "count": hit, "per_term": per}
    if salary_exact:
        val = str(salary_exact).strip()
        out["salary_exact"] = {"value": val,
                               "count": sum(1 for j in jobs if str(j.get("salary") or "") == val)}
    if field in ("salary", "all"):
        kn = [re.match(r"(\d+)-(\d+)K", str(j.get("salary", ""))) for j in jobs]
        low = sorted(int(m.group(1)) for m in kn if m)
        out["salary_low"] = {"n": len(low), "min": low[0] if low else None,
                             "median": low[len(low)//2] if low else None,
                             "max": low[-1] if low else None}
        high = sorted(int(m.group(2)) for m in kn if m)
        out["salary_high"] = {"n": len(high), "min": high[0] if high else None,
                              "median": high[len(high)//2] if high else None,
                              "max": high[-1] if high else None}
        pairs = [(int(m.group(1)), int(m.group(2)), j) for m, j in zip(kn, jobs) if m]
        if pairs:
            lo_job = min(pairs, key=lambda x: x[0])[2]
            hi_low_job = max(pairs, key=lambda x: x[0])[2]
            hi_up_job = max(pairs, key=lambda x: x[1])[2]
            out["salary_low"]["min_job"] = {"company": lo_job.get("company"), "title": lo_job.get("title"), "salary": lo_job.get("salary")}
            out["salary_low"]["max_job"] = {"company": hi_low_job.get("company"), "title": hi_low_job.get("title"), "salary": hi_low_job.get("salary")}
            out["salary_high"]["max_job"] = {"company": hi_up_job.get("company"), "title": hi_up_job.get("title"), "salary": hi_up_job.get("salary")}
    if field in ("skills", "all"):
        rules = {
            "Agent": r"Agent|智能体", "RAG": r"RAG|知识库|检索增强",
            "多模态": r"多模态|VLM", "从0到1": r"从0到1|0-1",
            "评测": r"评测|评估体系", "高并发": r"高并发|高性能",
        }
        out["skills"] = {k: sum(1 for j in jobs if re.search(v, str(j.get("jd", "")), re.I)) for k, v in rules.items()}
    if field in ("edu", "all"):
        c = {}
        for j in jobs:
            c[j.get("edu") or ""] = c.get(j.get("edu") or "", 0) + 1
        out["edu"] = dict(sorted(c.items(), key=lambda kv: -kv[1]))
    if field in ("exp", "all"):
        c = {}
        for j in jobs:
            c[j.get("exp") or ""] = c.get(j.get("exp") or "", 0) + 1
        out["exp"] = dict(sorted(c.items(), key=lambda kv: -kv[1]))
    if field in ("area", "all"):
        dis = ["南山区", "福田区", "宝安区", "龙岗区", "龙华区", "罗湖区", "光明区", "盐田区", "坪山区", "大鹏新区"]
        out["area"] = {dn: sum(1 for j in jobs if dn in str(j.get("area") or "")) for dn in dis}
    out["elapsed_ms"] = round((time.time()-t0)*1000, 1)
    return out

def _infer_edu(text):
    for e in ("博士", "硕士", "本科", "大专"):
        if e in text:
            return e
    return ""


def _skills_in(text):
    from skills import SKILLS
    low = text.lower()
    return [s for s in SKILLS if s.lower() in low]


def _infer_years(text):
    """优先读明确写的年限，其次从工作经历日期区间累加。"""
    m = re.search(r"(\d+(?:\.\d+)?)\s*年[^，。\n]{0,12}经验", text)
    if m:
        return float(m.group(1))
    m2 = re.search(r"工作经历(.*?)(项目作品|项目经历|技术栈|教育背景|教育经历|项目与荣誉|早期经历)", text, re.S)
    section = m2.group(1) if m2 else text
    spans = re.findall(
        r"(20\d{2})[.\-/年](\d{1,2})[^\d]{0,4}(?:-|–|—|至|~|到)\s*(?:(20\d{2})[.\-/年](\d{1,2})|至今)",
        section)
    months = 0
    for y1, m1, y2, m2 in spans:
        start = int(y1) * 12 + int(m1)
        if y2:
            end = int(y2) * 12 + int(m2)
        else:
            import datetime as _dt
            now = _dt.date.today()
            end = now.year * 12 + now.month
        if end > start:
            months += end - start
    if months:
        return round(months / 12, 1)
    return None


def format_recommend_answer(r):
    jobs = r.get("jobs") or []
    if not jobs:
        return "没有找到匹配的岗位。"
    lines = ["按你的简历（%s 年经验、%d 项技能）从 %d 个候选里筛出这些：" % (
        r.get("years"), r.get("skills_count"), r.get("candidates"))]
    for i, j in enumerate(jobs, 1):
        meta = "、".join(x for x in (j.get("salary"), j.get("exp"), j.get("edu"), j.get("area")) if x)
        matched = "、".join(j.get("matched") or []) or "无"
        lines.append("%d. %s | %s | %s（匹配：%s）" % (i, j.get("company"), j.get("title"), meta, matched))
    return "\n".join(lines)


def _term_hit(blob, words):
    """中文按子串，英文按单词边界，避免 RL 命中 URL。"""
    for w in words:
        if w.isascii():
            if re.search(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(w), blob):
                return True
        elif w in blob:
            return True
    return False


def tool_recommend_jobs(resume="", top=10, exclude=None, include=None):
    """根据简历推荐岗位：规则打分（经验硬筛 + IDF 技能覆盖 + 语义相似度），不调大模型。"""
    t0 = time.time()
    if not resume:
        return {"error": "没有简历内容，先把简历拖进来", "elapsed_ms": 0}
    try:
        import numpy as np
        import filter_search as fs
        from embedder import encode
        from skills import SKILLS
    except Exception as e:
        return {"error": "依赖加载失败：%s" % e, "elapsed_ms": 0}
    years = _infer_years(resume) or 0
    own = set(_skills_in(resume))
    df = {}
    for d in fs.docs:
        txt = (d.get("company", "") + " " + d.get("title", "") + " " + (d.get("jd") or "")).lower()
        for s in SKILLS:
            if s.lower() in txt:
                df[s] = df.get(s, 0) + 1
    n = len(fs.docs)
    idf = {s: n / max(1, df.get(s, 0)) for s in SKILLS}
    qv = encode([resume[:1500]], is_query=True)[0]
    sem = fs.V @ qv
    rows = []
    for i, d in enumerate(fs.docs):
        m = fs.meta_by_url.get(d.get("url"), {})
        lo, hi = fs.parse_exp_years(m.get("exp"))
        if lo is not None and not (lo <= years + 1 and years <= hi):
            continue
        jd_skills = set(_skills_in((m.get("jd") or "") + " " + (m.get("title") or "")))
        if not jd_skills:
            continue
        matched = jd_skills & own
        denom = sum(idf[s] for s in jd_skills) or 1.0
        cov = sum(idf[s] for s in matched) / denom
        title = str(m.get("title") or "")
        bonus = 0.0
        if any(w in title for w in ("产品经理", "产品负责人", "产品总监", "产品专家")) and "产品经理" not in resume:
            bonus -= 0.35
        if any(w in title for w in ("讲师", "导师", "培训", "教师", "教练")):
            bonus -= 0.3
        if "兼职" in title or "实习" in title:
            bonus -= 0.2
        if any(w in title for w in ("语音", "ASR", "TTS", "算法", "Agent", "智能体", "大模型", "LLM", "RAG", "应用开发")):
            bonus += 0.1
        score = 0.6 * cov + 0.3 * float(sem[i]) + bonus
        if exclude:
            blob = (str(m.get("title") or "") + " " + str(m.get("jd") or ""))
            if _term_hit(blob, exclude):
                continue
        if include:
            blob2 = (str(m.get("title") or "") + " " + str(m.get("jd") or ""))
            if not _term_hit(blob2, include):
                continue
        rows.append({"company": m.get("company"), "title": m.get("title"),
                     "salary": m.get("salary"), "exp": m.get("exp"), "edu": m.get("edu"),
                     "area": m.get("area"), "score": round(score, 3),
                     "matched": sorted(matched)[:8], "missing": sorted(jd_skills - own)[:5]})
    rows.sort(key=lambda x: -x["score"])
    return {"years": years, "skills_count": len(own), "candidates": len(rows),
            "jobs": rows[:int(top)], "elapsed_ms": round((time.time()-t0)*1000, 1)}


def tool_parse_resume(path):
    t0 = time.time()
    p = str(path).strip().strip('"')
    text = ""
    if p.lower().endswith(".docx"):
        import zipfile
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
        xml = re.sub(r"</w:p>", "\n", xml)
        text = re.sub(r"<[^>]+>", "", xml)
        text = re.sub(r"\n{2,}", "\n", text).strip()
    elif p.lower().endswith(".txt"):
        text = open(p, encoding="utf-8", errors="ignore").read()
    else:
        return {"error": "只支持 docx/txt", "elapsed_ms": round((time.time()-t0)*1000, 1)}
    skills_found = _skills_in(text)
    years = _infer_years(text)
    edu = _infer_edu(text)
    prefix = (edu + " · ") if edu else ""
    summary = ("%s%.1f 年经验，%d 项技能" % (prefix, years or 0, len(skills_found))) if years else ("%s%d 项技能" % (prefix, len(skills_found)))
    return {"chars": len(text), "text": text, "skills": skills_found, "years": years, "edu": edu,
            "summary": summary, "elapsed_ms": round((time.time()-t0)*1000, 1)}

def tool_gap_analysis(query, resume=""):
    t0 = time.time()
    fs = _filter_mod()
    q = str(query)
    target = None
    for d in fs.docs:
        m = fs.meta_by_url.get(d.get("url"), {})
        comp = str(m.get("company") or "")
        if comp and comp in q:
            target = m
            if str(m.get("title") or "")[:4] in q:
                break
    if target and target.get("jd"):
        target_text = "%s | %s\n%s" % (target.get("company"), target.get("title"), (target.get("jd") or "")[:2500])
    else:
        target_text = q
    try:
        res, p, sem, n, reasons = fs.search_filtered(q, 5)
    except Exception:
        res = []
    refs = [{"company": m.get("company"), "title": m.get("title"), "salary": m.get("salary")} for _, m in res[:3]]
    prompt = (
        "候选人简历：\n" + (resume or "无") + "\n\n"
        "目标岗位（完整要求）：\n" + target_text + "\n\n"
        "库内相似岗位（仅作市场参考）：" + json.dumps(refs, ensure_ascii=False) + "\n\n"
        "把目标岗位的硬性要求逐条列出（学历、年限、技能、行业或项目经验、其他），"
        "每条判断候选人是否满足：满足 / 部分 / 不满足。必须给两份依据："
        "jd_evidence 摘录岗位原文，resume_evidence 摘录简历原文；简历里找不到就填 \"无\"，且 status 不能是满足或部分。"
        "只输出 JSON：{\"requirements\": [{\"req\": \"要求\", \"status\": \"满足|部分|不满足\", \"jd_evidence\": \"岗位原文\", \"resume_evidence\": \"简历原文或 无\"}], \"advice\": \"一句话建议\"}。"
    )
    raw = generate(prompt, temperature=0.2, no_thinking=(os.environ.get("JD_NO_THINKING", "1") == "1"))
    obj = _extract_json(raw)
    out = {"analysis": raw, "references": refs,
           "target": {"company": target.get("company"), "title": target.get("title")} if target else None,
           "elapsed_ms": round((time.time() - t0) * 1000, 1)}
    if isinstance(obj, dict) and obj.get("requirements"):
        reqs = obj.get("requirements", [])
        for x in reqs:
            if isinstance(x, dict):
                ev = str(x.get("resume_evidence") or "").strip()
                if x.get("status") in ("满足", "部分") and (not ev or ev == "无"):
                    x["status"] = "不满足"
                    x["resume_evidence"] = "简历未提及"
        out.update({"requirements": reqs, "advice": obj.get("advice", ""),
                    "analysis": json.dumps(obj, ensure_ascii=False)})
    elif isinstance(obj, dict) and ("matches" in obj or "gaps" in obj):
        out.update({"matches": obj.get("matches", []), "gaps": obj.get("gaps", []), "advice": obj.get("advice", "")})
    return out


def format_gap_answer(r):
    """把 gap_analysis 的结构化结果拼成回答：要求逐条核对表。"""
    lines = []
    tg = r.get("target")
    if tg and tg.get("company"):
        lines.append("目标岗位：%s | %s" % (tg.get("company"), tg.get("title")))
        lines.append("")
    reqs = r.get("requirements") or []
    if reqs:
        lines.append("要求核对（满足 / 部分 / 不满足）：")
        for x in reqs:
            lines.append("· [%s] %s" % (x.get("status") or "", x.get("req") or ""))
            jd = str(x.get("jd_evidence") or x.get("evidence") or "").strip()
            rs = str(x.get("resume_evidence") or "").strip()
            if jd:
                lines.append("  岗位依据：%s" % jd[:80])
            if rs:
                lines.append("  简历依据：%s" % rs[:80])
    else:
        ms = r.get("matches") or []
        gs = r.get("gaps") or []
        if ms:
            lines.append("匹配点：")
            lines.extend("· " + str(x) for x in ms[:4])
        if gs:
            lines.append("缺口：")
            lines.extend("· " + str(x) for x in gs[:4])
    adv = r.get("advice")
    if adv:
        lines.append("建议：" + str(adv))
    refs = r.get("references") or []
    if refs:
        lines.append("参考岗位（库内相似，部分公司名已脱敏）：")
        for i, x in enumerate(refs, 1):
            parts = [x.get("company") or "未标注", x.get("title") or ""]
            if x.get("salary"):
                parts.append(str(x.get("salary")))
            lines.append("%d. %s" % (i, " | ".join(p for p in parts if p)))
    return "\n".join(lines).strip()


TOOL_FN = {
    "search_jobs": tool_search_jobs,
    "market_stats": tool_market_stats,
    "gap_analysis": tool_gap_analysis,
    "parse_resume": tool_parse_resume,
    "recommend_jobs": tool_recommend_jobs,
}

PLAN_SYS = """你是求职助手 jd-agent 的规划器。可用工具：
{TOOLS}
规则：一次只调一个工具；同一个工具不要重复调用；拿到足够信息就 final。只输出 JSON，不要多余文字。
注意：如果已检索到 3 条以上岗位，不要再调 search_jobs（除非用户明确要求换条件）；工具返回的 jobs 已含经验/学历/薪资字段，直接从结果里总结。
如果用户只是打招呼、寒暄或问与求职无关的事，直接 action=final，回答一句话即可，不要自我介绍、不要罗列功能、不要引导用户。
调用 search_jobs 时，query 必须保留用户原话里的条件词（双休、50K、本科、经验年限、否定词等），不要改写成泛化查询。
回答要简短，但列举类问题（如「有哪些岗位」「有什么方向」）至少给出 3 条具体信息，不要只举一个例子；差距分析类回答必须同时给出匹配点和缺口，不能只列缺口；其余问题直接给结论，不写开场白。
回答涉及具体岗位时，每一条都必须带来源，格式固定为「（来源：公司名 | 岗位标题）」；列表里漏标的条目视为无来源。
统计类问题（有多少、多少条、中位数、占比）必须调 market_stats，用返回的 count 或字段分布回答；问某个关键词有多少岗位时用 keyword 参数；问薪资上限中位数用 field=salary 返回的 salary_high；问薪资字段正好等于某值的数量用 salary_exact；问「A 或 B」有多少条时用 keywords 传多个词，按返回的并集 count 回答，不要自己加总；回答里写明「全库统计」；不要拿 search_jobs 的条数当全库统计，也不要把单个岗位当成统计结论。
格式：
{{"thought": "为什么这一步", "action": "tool", "tool": "工具名", "args": {{...}}}}
或
{{"thought": "为什么结束", "action": "final", "answer": "最终回答"}}"""

def _extract_json(s):
    m = re.search(r"\{.*\}", s, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    # 截断的 JSON：直接抠 answer 字段
    m2 = re.search(r'"answer"\s*:\s*"(.*)', s, re.S)
    if m2:
        ans = m2.group(1).rstrip().rstrip('"').replace('\\n', '\n').replace('\\"', '"')
        return {"thought": "", "action": "final", "answer": ans}
    return None

def format_search_answer(r):
    """把 search_jobs 的结构化结果直接拼成回答，省掉 LLM 调用。"""
    jobs = r.get("jobs") or []
    if not jobs:
        return "没有找到符合条件的岗位。"
    lines = ["为你找到 %d 个岗位（全库检索）：" % len(jobs)]
    for i, j in enumerate(jobs, 1):
        head = "%s | %s" % (j.get("company") or "未标注", j.get("title") or "")
        meta = [str(j[k]) for k in ("salary", "exp", "edu", "area") if j.get(k)]
        lines.append("%d. %s%s" % (i, head, ("，" + "，".join(meta)) if meta else ""))
        lines.append("   来源：%s | %s" % (j.get("company") or "未标注", j.get("title") or ""))
    return "\n".join(lines)


SEARCH_STOP = ("差距", "匹配", "简历", "分析", "统计", "多少条", "几条", "薪资中位", "为什么")

# 只有带硬结构条件时才走模板直答；语义/环境类问题交给 LLM 判断
STRUCT_SIGNALS = ("深圳", "广州", "东莞", "惠州", "南山", "福田", "宝安", "龙岗", "龙华", "罗湖",
                  "本科", "硕士", "博士", "大专", "年经验", "年以上",
                  "大厂", "国企", "央企", "创业公司", "小公司", "应届", "外包", "上市")

# 带技能/领域词的问题需要语义判断，不能走模板
_EXCLUDE_RE = re.compile(r"(?:不要|不做|非|排除|不想做|不投)([A-Za-z][A-Za-z ]{1,15}|[\u4e00-\u9fa5]{2,8})")
_EXCLUDE_SUFFIX = ("的岗位", "岗位", "职位", "工作", "机会", "的")
_EXCLUDE_GROUPS = None


def _exclude_groups():
    global _EXCLUDE_GROUPS
    if _EXCLUDE_GROUPS is None:
        try:
            p = os.path.join(ROOT, "data", "filters.json")
            _EXCLUDE_GROUPS = {k: v for k, v in json.load(open(p, encoding="utf-8")).items() if not str(k).startswith("_")}
        except Exception:
            _EXCLUDE_GROUPS = {}
    return _EXCLUDE_GROUPS


_INCLUDE_RE = re.compile(r"(?:只要|必须|需要|要求|包含)([A-Za-z][A-Za-z ]{1,15}|[\u4e00-\u9fa5]{2,8})")
_INCLUDE_GROUPS = None


def _include_groups():
    global _INCLUDE_GROUPS
    if _INCLUDE_GROUPS is None:
        try:
            p = os.path.join(ROOT, "data", "filters.json")
            _INCLUDE_GROUPS = {k: v for k, v in json.load(open(p, encoding="utf-8")).items() if not str(k).startswith("_")}
        except Exception:
            _INCLUDE_GROUPS = {}
    return _INCLUDE_GROUPS


def parse_includes(q):
    groups = _include_groups()
    out = []
    for m in _INCLUDE_RE.finditer(q):
        term = m.group(1).strip()
        for suf in _EXCLUDE_SUFFIX:
            if term.endswith(suf) and len(term) > len(suf):
                term = term[: -len(suf)]
                break
        if len(term) < 2:
            continue
        hit = None
        for key, words in groups.items():
            if term == key or term in words:
                hit = words
                break
        out.extend(hit if hit else [term])
    return list(dict.fromkeys(out))


def parse_excludes(q):
    """从问句里抽否定对象；命中 data/excludes.json 的组就展开成整组词。"""
    groups = _exclude_groups()
    out = []
    for m in _EXCLUDE_RE.finditer(q):
        term = m.group(1).strip()
        for suf in _EXCLUDE_SUFFIX:
            if term.endswith(suf) and len(term) > len(suf):
                term = term[: -len(suf)]
                break
        if len(term) < 2:
            continue
        hit = None
        for key, words in groups.items():
            if term == key or term in words:
                hit = words
                break
        out.extend(hit if hit else [term])
    return list(dict.fromkeys(out))


SEMANTIC_TERMS = ("Agent", "智能体", "RAG", "大模型", "LLM", "语音", "ASR", "TTS", "多模态",
                  "算法", "产品", "提示词", "微调", "具身", "机器人", "数字人", "医疗", "金融",
                  "教育", "电商", "开源", "论文", "高并发", "带团队", "老板", "团队", "客服", "风控", "直播")


def _is_simple_search(q):
    if any(w in q for w in SEARCH_STOP):
        return False
    if not any(w in q for w in ("岗位", "职位", "机会", "招聘", "公司")):
        return False
    if any(w in q for w in SEMANTIC_TERMS):
        return False
    return any(w in q for w in STRUCT_SIGNALS)


def _strict_constraints(q):
    """从问题里抽硬条件：必须含的关键词 + 经验区间"""
    must = [w for w in ("MCP", "RAG", "LangGraph", "LangChain", "多智能体",
                        "Function Calling", "Python", "向量数据库") if w.lower() in q.lower()]
    exp = None
    m = re.search(r"(\d+)\s*[-到]\s*(\d+)\s*年", q)
    if m:
        exp = (int(m.group(1)), int(m.group(2)))
    return must, exp


def _answer_count_and_list(question, k=5):
    """同时问数量和名单：全量计数 + 严格过滤，不走 top-k 凑数"""
    must, exp = _strict_constraints(question)
    if not must and not exp:
        return None
    jobs = json.load(open(ROOT + "/data/jd_final_new.json", encoding="utf-8"))
    hits = []
    for j in jobs:
        t = ((j.get("jd") or "") + " " + (j.get("title") or "")).lower()
        if must and not any(w.lower() in t for w in must):
            continue
        if exp:
            mm = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", j.get("exp") or "")
            if not mm:
                continue
            if not (int(mm.group(1)) <= exp[0] and exp[1] <= int(mm.group(2))):
                continue
        hits.append(j)
    if not hits:
        return "按硬条件（%s）过滤后没有岗位。可以去掉某个条件再问。" % "、".join(must + ([f"经验{exp[0]}-{exp[1]}年"] if exp else []))
    cond = "、".join(must)
    if exp:
        cond += ("、" if cond else "") + "经验 %d-%d 年" % exp
    lines = ["共 %d 家满足条件（%s）：" % (len(hits), cond)]
    for j in hits[:k]:
        lines.append("- %s | %s | %s | %s | %s" % (j.get("company"), j.get("title"),
                    j.get("salary") or "面议", j.get("exp") or "", j.get("area") or ""))
    if len(hits) > k:
        lines.append("（只列前 %d 家，共 %d 家；要全部可以问「列出全部」）" % (k, len(hits)))
    return "\n".join(lines)


def run_agent(question, resume_text="", history=None, verbose=True):
    trace = []
    try:
        from stat_router import try_answer
        ROUTER_SKIP = ("差多少", "差距", "差什么", "还差", "我投", "投递", "匹配", "推荐", "适合我的")
        routed = None if any(w in question for w in ROUTER_SKIP) else try_answer(question)
    except Exception:
        routed = None
    if routed:
        trace.append({"step": 1, "action": "rule", "answer": routed})
        if verbose:
            print("  [rule] " + routed[:160], flush=True)
        return routed, trace
    if any(w in question for w in ("投递", "帮我投", "投一下", "投简历", "面试", "谈薪", "offer",
                                "内推", "背调", "值得去", "要不要去")):
        _refuse = ("这类我做不了：投递、面试、谈薪、公司内情都不处理。"
                   "我只负责按简历找岗位、算差距、给推荐和理由。")
        return _refuse, [{"step": 1, "tool": "boundary", "note": "边界问题直接拒绝"}]

    try:
        import intake as _intake
        _need = _intake.peek() or (not resume_text and any(w in question for w in ("推荐", "最适合", "能投哪些", "投哪些")))
    except Exception:
        _need = False
    if _need:
        try:
            _st = _intake.step(question)
        except Exception:
            _st = None
        if _st and _st.get("ask"):
            return _st["ask"], [{"step": 1, "tool": "intake_ask", "note": "无简历，先问信息"}]
        if _st and _st.get("done"):
            _g = _gap_recommend(question, resume_text=_st.get("resume"), facts_file=_st.get("facts_file"))
            if _g:
                return _g, [{"step": 1, "tool": "gap_rank", "note": "用自述信息算差距"}]
        # bypass / 其他情况：继续正常流程

    _cont = False
    try:
        _stq = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                           "data", "session_state.json"), encoding="utf-8"))
        if _stq.get("intent") == "gap_rank" and not any(
                w in question for w in ("推荐", "最适合", "能投哪些", "投哪些")):
            _cont = _judge_continue(question, _stq)
    except Exception:
        _cont = False
    if _cont or any(w in question for w in ("推荐", "最适合", "能投哪些", "投哪些")):
        _gapped = _gap_recommend(question, resume_text)
        if _gapped:
            return _gapped, [{"step": 1, "tool": "gap_rank", "note": "命中+差距统一排序"}]
        if resume_text:
            try:
                _ex = parse_excludes(question)
                _inc = parse_includes(question)
                _r = tool_recommend_jobs(resume_text, 10, exclude=_ex, include=_inc)
                if _r.get("jobs"):
                    _ans = "（该方向未做要求抽取，仅按技能匹配排序）\n" + format_recommend_answer(_r)
                    return _ans, [{"step": 1, "tool": "recommend_jobs", "note": "未抽取，回退技能匹配"}]
            except Exception:
                pass

    _hard = _strict_constraints(question)
    _LISTY = any(w in question for w in ("有几家", "多少个", "多少家", "几个", "多少条", "有哪些", "分别是谁", "叫什么", "列出"))
    _EXPLAIN = any(w in question for w in ("特点", "为什么", "怎么", "如何", "要改", "缺什么", "差什么", "除了", "哪些地方", "影响", "建议", "趋势", "分布", "差别", "不要求", "要求什么"))
    if (_hard[0] or _hard[1]) and _LISTY and not _EXPLAIN:
        try:
            _ans2 = _answer_count_and_list(question)
            if _ans2:
                return _ans2, [{"step": 1, "tool": "strict_count", "note": "数量+名单严格过滤"}]
        except Exception:
            pass
    if _is_simple_search(question):
        try:
            _r = tool_search_jobs(question, 5)
            _ans = format_search_answer(_r)
            if verbose:
                print("  [template] search_jobs -> %d jobs" % len(_r.get("jobs") or []), flush=True)
            return _ans, [{"step": 1, "tool": "search_jobs", "answer": _ans, "note": "简单检索题直接拼答"}]
        except Exception:
            pass

    history_text = ""
    if history:
        history_text = "\n".join(f"用户：{q}\n助手：{a}" for q, a in history)
    _rc = None
    if resume_text:
        try:
            import resume_context
            _rc = resume_context.get_resume_context(resume_text)
        except Exception:
            _rc = None
    for step in range(MAX_STEPS):
        t0 = time.time()
        try:
            import context_pick as _cp
            _state = ("简历已载入（%d 字）" % len(resume_text)) if resume_text else "无简历"
            _body, _tok, _detail = _cp.assemble("plan", question, state_text=_state, history_text=history_text,
                                                store={"sections": _rc["sections"]} if _rc else None,
                                                digest=_rc["digest"] if _rc else None)
        except Exception:
            _body = "对话历史：%s\n用户问题：%s" % ((history_text or "无")[:1500], question)
        prompt = PLAN_SYS.format(TOOLS=json.dumps(TOOLS, ensure_ascii=False)) + "\n\n" + _body + "\n下一步？"
        if step == MAX_STEPS - 1:
            try:
                import context_pick as _cp2
                _st2 = ("简历已载入（%d 字）" % len(resume_text)) if resume_text else "无简历"
                _body2, _tok2, _d2 = _cp2.assemble("answer", question, state_text=_st2,
                                                    history_text=history_text, search_text=history_text,
                                                    store={"sections": _rc["sections"]} if _rc else None,
                                                    digest=_rc["digest"] if _rc else None)
                prompt = ("你是求职助手。根据已有工具结果直接回答，只输出回答文本，不要调用工具。\n" + _body2)
            except Exception:
                prompt = ("你是求职助手。根据下面已有的工具结果，直接回答用户问题，只输出回答文本，不要调用工具。\n"
                          "用户问题：" + question + "\n工具结果：\n" + history_text[-3000:])
        try:
            raw = generate(prompt, temperature=0.2, no_thinking=(os.environ.get("JD_NO_THINKING", "1") == "1"))
        except Exception as e:
            print("PLAN FAILED:", e)
            print("PROMPT LEN:", len(prompt))
            print("PROMPT HEAD:", prompt[:400].replace("\n", " | "))
            print("PROMPT TAIL:", prompt[-300:].replace("\n", " | "))
            raise
        plan_ms = round((time.time()-t0)*1000, 1)
        act = _extract_json(raw)
        if not act:
            act = {"thought": "解析失败，直接回答", "action": "final", "answer": raw}
        if act.get("action") == "final":
            trace.append({"step": step+1, "action": "final", "thought": act.get("thought", ""),
                          "ms": plan_ms})
            if verbose:
                for tr in trace:
                    ms = tr.get("ms") or (tr.get("plan_ms", 0) + tr.get("tool_ms", 0))
                    print(f"  [{tr['step']}] {tr.get('tool') or tr['action']} · {ms}ms · {tr.get('thought','')[:60]}")
            return act.get("answer", raw), trace
        tool = act.get("tool")
        args = act.get("args") or {}
        if tool not in TOOL_FN:
            history_text += f"\n步骤{step+1}: 未知工具 {tool}"
            continue
        if verbose:
            print(f"  [{step+1}] {tool}({json.dumps(args, ensure_ascii=False)[:60]})", flush=True)
        if tool == "gap_analysis" and not args.get("resume") and resume_text:
            args["resume"] = resume_text
        if tool == "recommend_jobs" and not args.get("resume") and resume_text:
            args["resume"] = resume_text
        try:
            result = TOOL_FN[tool](**args)
        except Exception as e:
            result = {"error": str(e)}
        t_ms = round((time.time()-t0)*1000 - plan_ms, 1)
        if tool == "recommend_jobs" and isinstance(result, dict) and result.get("jobs"):
            ans = format_recommend_answer(result)
            trace.append({"step": step + 1, "tool": tool, "args": args,
                          "thought": "推荐结果直接作答", "plan_ms": plan_ms, "tool_ms": t_ms})
            return ans, trace
        if tool == "gap_analysis" and isinstance(result, dict) and (result.get("requirements") or result.get("matches") or result.get("gaps")):
            ans = format_gap_answer(result)
            trace.append({"step": step + 1, "tool": tool, "args": args,
                          "thought": "gap_analysis 结构化结果直接作答", "plan_ms": plan_ms, "tool_ms": t_ms})
            return ans, trace
        trace.append({"step": step+1, "tool": tool, "args": args, "thought": act.get("thought",""),
                      "result": str(result), "plan_ms": plan_ms, "tool_ms": t_ms})
        if verbose:
            print(f"     → {str(result)[:100]}", flush=True)
        history_text += f"\n步骤{step+1}: 调 {tool}({json.dumps(args, ensure_ascii=False)}) → {str(result)}"
    return "达到最大步数", trace

if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "我想找能自己搭 Agent 平台的岗位，深圳薪资什么水平"
    print("问题:", q)
    t0 = time.time()
    ans, trace = run_agent(q)
    print("\n回答:", ans)
    print(f"\n总耗时 {time.time()-t0:.1f}s · 步数 {len(trace)}")


def _judge_continue(question, st):
    """上一轮是差距推荐时，判断这句是继续要更多，还是换了新话题。"""
    try:
        n = len(st.get("given") or [])
        prompt = ("上一轮任务：按差距给求职者推荐岗位，已经给过 %d 个。\n"
                  "用户下一句：「%s」\n"
                  "这句是在继续要更多岗位，还是换了新话题？只回答一个词：continue 或 new。") % (n, question)
        raw = generate(prompt, temperature=0.0, no_thinking=True)
        return str(raw or "").strip().lower().startswith("c")
    except Exception:
        return False


def _gap_recommend(question, resume_text=None, facts_file=None):
    """推荐/最适合/差距类问题走差距管线；失败或空结果返回 None，调用方回退打分。"""
    import subprocess, sys as _sys
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    sal = re.search(r"(\d+)\s*[kK]", question)
    st_path = os.path.join(root, "data", "session_state.json")
    try:
        st = json.load(open(st_path, encoding="utf-8"))
    except Exception:
        st = {"given": [], "threshold": 0.6}
    given = st.get("given") or []
    more = any(w in question for w in ("再推荐", "还有", "换一批", "继续", "更多", "其他"))
    threshold = st.get("threshold") or 0.6
    if more and given:
        threshold = round(threshold + 0.1, 2)
    env = dict(os.environ)
    env.update({
        "GOAL_GAP": str(max(threshold, float(os.environ.get("JD_GOAL_GAP", "0.6")))),
        "GOAL_EXCLUDE": json.dumps(given, ensure_ascii=False),
        "GOAL_MORE": "1" if more else "0",
        "GOAL_SALARY": str(int(sal.group(1)) if sal else 20),
        "GOAL_TARGET": "5",
        "GOAL_TEXT": question[:120],
        "GOAL_FACTS_FILE": facts_file or "",
        "PYTHONIOENCODING": "utf-8",
    })
    try:
        subprocess.run([_sys.executable, os.path.join(here, "agent_loop.py")], cwd=root,
                       env=env, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rows = json.load(open(os.path.join(root, "data", "agent_loop_last.json"), encoding="utf-8"))
    except Exception:
        return None
    if not rows:
        return None
    try:
        new_urls = [r.get("url") for r in rows[:5] if r.get("url") and r.get("url") not in given]
        st["given"] = (given + new_urls)[-200:]
        st["threshold"] = threshold
        st["intent"] = "gap_rank"
        json.dump(st, open(st_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    strict = [r for r in rows[:5] if r.get("tier") == "strict"]
    relaxed = [r for r in rows[:5] if r.get("tier") != "strict"]
    out = []
    if strict:
        out.append("严格达标：")
        for i, r in enumerate(strict, 1):
            out.append("%d. %s｜%s｜%s｜差距 %.2f" % (i, r.get("company"), r.get("title"), r.get("salary") or "面议", r.get("gap", 0)))
    if relaxed:
        out.append("放宽纳入（没那么匹配，也能看看）：")
        for i, r in enumerate(relaxed, len(strict) + 1):
            out.append("%d. %s｜%s｜%s｜差距 %.2f" % (i, r.get("company"), r.get("title"), r.get("salary") or "面议", r.get("gap", 0)))
    if not out:
        return None
    return "\n".join(out)
