# -*- coding: utf-8 -*-
"""统计类问题规则路由：命中就直接算、用模板作答，不走 LLM。"""
import json, os, re
from config import ROOT

_DISTRICTS = ["南山", "福田", "宝安", "龙岗", "龙华", "罗湖", "光明", "盐田", "坪山", "大鹏"]
_EDUS = ["博士", "硕士", "本科", "大专", "学历不限"]
_EXPS = ["在校/应届", "1年以内", "1-3年", "3-5年", "5-10年", "10年以上", "经验不限"]

def _ms(**kw):
    from agent import tool_market_stats
    return tool_market_stats(**kw)

def _jobs():
    return json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))

def _company_answer(q):
    if not ("薪资" in q and ("公司" in q or "「" in q or "」" in q)):
        return None
    try:
        jobs = _jobs()
    except Exception:
        return None
    names = {str(j.get("company")) for j in jobs if j.get("company") and len(str(j.get("company"))) >= 2}
    hit = [n for n in names if n in q]
    if not hit:
        return None
    name = max(hit, key=len)
    recs = [j for j in jobs if j.get("company") == name][:3]
    if not recs:
        return None
    lines = []
    for r in recs:
        lines.append("「%s」的「%s」：薪资 %s，%s，%s，%s" % (
            name, r.get("title"), r.get("salary") or "未写", r.get("exp") or "经验未写",
            r.get("edu") or "学历未写", r.get("area") or "地区未写"))
    return "；".join(lines) + "。"

def _keyword_terms(q):
    m = re.search(r"(?:提到|写了|写有|包括)\s*([^？?。；]+)", q)
    if not m:
        return []
    seg = re.split(r"(?:的)?(?:JD|jd|岗位)", m.group(1))[0]
    seg = seg.strip(" 「」\"'")
    terms = [t.strip() for t in re.split(r"\s*(?:或|/|、)\s*", seg) if t.strip()]
    return [t for t in terms if 1 <= len(t) <= 20]

def _filters_from(q):
    qn = q.replace(" ", "")
    f = {}
    for d in _DISTRICTS:
        if d in qn:
            f["area"] = d
            break
    neg = ("不是" in qn) or ("不要求" in qn) or ("不要" in qn)
    if "学历不限" in qn:
        f["edu"] = "学历不限"
    else:
        for e in _EDUS:
            if e in qn and ("要求" in qn or "学历" in qn or "接受" in qn or "不是" in qn):
                f["edu_not" if neg else "edu"] = e
                break
    for e in _EXPS:
        if e in qn:
            f["exp"] = e
            break
    m = re.search(r"薪资下限(?:不低于|≥|>=)(\d+)K", qn)
    if m:
        f["salary_min"] = int(m.group(1))
    return f

def _desc(f, terms):
    parts = []
    for k, v in f.items():
        if k == "edu":
            parts.append("学历 %s" % v)
        elif k == "exp":
            parts.append("经验 %s" % v)
        elif k == "area":
            parts.append("%s区" % v)
        elif k == "salary_min":
            parts.append("薪资下限 ≥%sK" % v)
        elif k.endswith("_not"):
            parts.append("学历不是 %s" % v if k == "edu_not" else "经验不是 %s" % v)
        else:
            parts.append("%s %s" % (k, v))
    if terms:
        parts.append("提到「%s」" % "／".join(terms))
    return "、".join(parts) or "全库"

def _count_answer(q):
    if "多少" not in q:
        return None
    terms = _keyword_terms(q)
    if not terms:
        m = re.search(r"(?:要求|需要|熟悉)\s*([A-Za-z][A-Za-z0-9 +/.#-]*(?:\s*或\s*[A-Za-z][A-Za-z0-9 +/.#-]*)?)", q)
        if m:
            terms = [x.strip() for x in re.split(r"\s*或\s*", m.group(1)) if x.strip()][:3]
    f = _filters_from(q)
    # 关键词问题优先（避免把「要求硕士」当成关键词）
    if terms and not f:
        if len(terms) > 1:
            r = _ms(field="all", keywords=terms)
            n = r.get("keywords_any", {}).get("count", 0)
        else:
            r = _ms(field="all", keyword=terms[0])
            n = r.get("keyword", {}).get("count", 0)
        return "全库统计：提到「%s」的 JD 共 %d 条（全库 1535 条）。" % ("／".join(terms), n)
    if f or terms:
        kwargs = {"field": "all", "filters": f or None}
        if len(terms) > 1:
            kwargs["keywords"] = terms
        elif terms:
            kwargs["keyword"] = terms[0]
        r = _ms(**kwargs)
        if len(terms) > 1:
            n = r.get("keywords_any", {}).get("count", 0)
        elif terms:
            n = r.get("keyword", {}).get("count", 0)
        else:
            n = r.get("count", 0)
        return "全库统计：%s的岗位共 %d 条（全库 1535 条）。" % (_desc(f, terms), n)
    return None

def _salary_answer(q):
    if "薪资" not in q:
        return None
    if "中位数" in q:
        upper = "上限" in q
        r = _ms(field="salary")
        blk = r.get("salary_high" if upper else "salary_low", {})
        if blk.get("median") is None:
            return None
        return "全库统计：薪资%s的中位数是 %sK（有效样本 %d 条）。" % (
            "上限" if upper else "下限", blk["median"], blk.get("n", 0))
    m = re.search(r"薪资字段(?:正好|刚好)?\s*(?:是|为)?\s*([0-9]+-[0-9]+K(?:·[0-9]+薪)?)", q)
    if m and "多少" in q:
        r = _ms(field="all", salary_exact=m.group(1))
        n = r.get("salary_exact", {}).get("count", 0)
        return "全库统计：薪资字段正好是 %s 的岗位有 %d 条。" % (m.group(1), n)
    if ("最低" in q or "最高" in q) and ("下限" in q or "上限" in q):
        r = _ms(field="salary")
        low = "下限" in q
        key = "salary_low" if low else "salary_high"
        blk = r.get(key, {})
        job = blk.get("min_job") if "最低" in q else blk.get("max_job")
        if job:
            return "全库统计：薪资%s%s的是「%s」，薪资 %s（%s）。" % (
                "下限" if low else "上限", "最低" if "最低" in q else "最高",
                job.get("title"), job.get("salary"), job.get("company"))
        val = blk.get("min") if "最低" in q else blk.get("max")
        if val is not None:
            return "全库统计：薪资%s%s为 %sK。" % ("下限" if low else "上限", "最低" if "最低" in q else "最高", val)
    return None

def try_answer(q):
    q = (q or "").strip()
    if not q:
        return None
    for fn in (_company_answer, _salary_answer, _count_answer):
        try:
            out = fn(q)
        except Exception:
            out = None
        if out:
            return out
    return None
