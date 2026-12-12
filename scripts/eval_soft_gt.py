#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""软性查询确定性评测：用规则从全量 JD 算相关集（GT），再看当前链路 top5 的 precision/recall/coverage。

规则字段：any/all/none_of/company_in/company_not_in/salary_min/edu/edu_not/area/exp_min
"""
import argparse, json, os, re, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import ROOT
import filter_search

META = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))
_COMP = json.load(open(os.path.join(ROOT, "data", "companies_final.json"), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, "data", "companies_final.json")) else []
COMPANIES = {c.get("name") or "": c for c in _COMP}


def parse_salary(s):
    m = re.match(r"(\d+)-(\d+)K", str(s or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def exp_range(s):
    s = str(s or "")
    if "不限" in s: return (0, 99)
    if "应届" in s or "在校" in s: return (0, 2)
    m = re.search(r"(\d+)\s*-\s*(\d+)\s*年", s)
    if m: return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d+)\s*年\s*以内", s)
    if m: return (0, int(m.group(1)))
    m = re.search(r"(\d+)\s*年以上", s)
    if m: return (int(m.group(1)), 99)
    return (None, None)


def match(rule, m):
    text = (m.get("jd") or "") + " " + (m.get("title") or "")
    company = m.get("company") or ""
    if "any" in rule and not any(w in text for w in rule["any"]):
        return False
    if "any_groups" in rule and not all(any(w in text for w in g) for g in rule["any_groups"]):
        return False
    if "company_or_text_in" in rule and not any(w in company or w in text for w in rule["company_or_text_in"]):
        return False
    if "all" in rule and not all(w in text for w in rule["all"]):
        return False
    if "none_of" in rule and any(w in text for w in rule["none_of"]):
        return False
    comp = COMPANIES.get(company) or {}
    if "financing_in" in rule and str(comp.get("financing") or "") not in rule["financing_in"]:
        return False
    if "size_in" in rule and str(comp.get("size") or "") not in rule["size_in"]:
        return False
    if "company_or_size" in rule:
        ok_c = any(w in company for w in rule["company_or_size"].get("companies", []))
        ok_s = str(comp.get("size") or "") in rule["company_or_size"].get("sizes", [])
        if not (ok_c or ok_s):
            return False
    if "company_in" in rule and not any(w in company for w in rule["company_in"]):
        return False
    if "company_not_in" in rule and any(w in company for w in rule["company_not_in"]):
        return False
    if "salary_min" in rule:
        lo, _ = parse_salary(m.get("salary"))
        if lo is None or lo < rule["salary_min"]:
            return False
    if "edu" in rule and rule["edu"] not in (m.get("edu") or ""):
        return False
    if "edu_not" in rule and any(w in (m.get("edu") or "") for w in rule["edu_not"]):
        return False
    if "area" in rule and rule["area"] not in (m.get("area") or ""):
        return False
    if "exp_any" in rule and not any(w in str(m.get("exp") or "") for w in rule["exp_any"]):
        return False
    if "exp_min" in rule:
        lo, hi = exp_range(m.get("exp"))
        if lo is None or not (lo <= rule["exp_min"] <= hi):
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", default=os.path.join(ROOT, "data", "eval_soft_gt.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "eval_soft_gt_result.json"))
    ap.add_argument("--topk", type=int, default=5)
    ap.add_argument("--pool", type=int, default=5)
    a = ap.parse_args()
    rules = json.load(open(a.rules, encoding="utf-8"))
    rows = []
    sum_p = sum_r = sum_c = 0.0
    for rule in rules:
        gt_urls = {m.get("url") for m in META if match(rule, m)}
        res, p, sem, n, reasons = filter_search.search_filtered(rule["query"], a.pool)
        cands = [m for _, m in res[:a.pool]]
        if os.environ.get("JD_RERANK", "1") == "1":
            try:
                from rerank import rerank
                cands = rerank(rule["query"], cands, k=a.pool, top_n=a.pool)
            except Exception:
                pass
        top = [(m.get("url"), m.get("company"), m.get("title")) for m in cands[:a.topk]]
        hits = sum(1 for u, _, _ in top if u in gt_urls)
        prec = hits / max(1, len(top))
        rec = hits / len(gt_urls) if gt_urls else 0.0
        cov = hits / min(a.topk, len(gt_urls)) if gt_urls else 0.0
        sum_p += prec; sum_r += rec; sum_c += cov
        rows.append({"id": rule["id"], "query": rule["query"], "gt": len(gt_urls),
                     "hits": hits, "precision": round(prec, 3), "recall": round(rec, 3),
                     "coverage": round(cov, 3),
                     "top": [{"company": c, "title": t, "hit": u in gt_urls} for u, c, t in top]})
        print("%s gt=%d hit=%d p=%.2f r=%.2f %s" % (rule["id"], len(gt_urls), hits, prec, rec, rule["query"]), flush=True)
    n = len(rules)
    out = {"n": n, "topk": a.topk, "mean_precision": round(sum_p/n, 3),
           "mean_recall": round(sum_r/n, 3), "mean_coverage": round(sum_c/n, 3), "rows": rows}
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("MEAN precision=%.3f recall=%.3f coverage=%.3f" % (out["mean_precision"], out["mean_recall"], out["mean_coverage"]))


if __name__ == "__main__":
    main()
