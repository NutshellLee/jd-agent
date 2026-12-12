#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证 data/eval_answer_set.json 的 ground truth 能否从 data/jd_final_new.json 复算出来。"""
import argparse, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "jd_final_new.json")
SET = os.path.join(ROOT, "data", "eval_answer_set.json")


def low_of(r):
    m = re.match(r"(\d+)-(\d+)K", str(r.get("salary") or ""))
    return int(m.group(1)) if m else None


def high_of(r):
    m = re.match(r"(\d+)-(\d+)K", str(r.get("salary") or ""))
    return int(m.group(2)) if m else None


def cond_match(r, c):
    if "field" in c:
        v = str(r.get(c["field"]) or "")
        if "equals" in c: return v == c["equals"]
        if "contains" in c: return c["contains"] in v
        if "not_equals" in c: return v != c["not_equals"]
    if "jd_regex" in c:
        flags = re.I if "i" in (c.get("flags") or "") else 0
        return re.search(c["jd_regex"], str(r.get("jd") or ""), flags) is not None
    if "salary_exact" in c:
        return str(r.get("salary") or "") == str(c["salary_exact"])
    if "salary_lower_gte" in c:
        lo = low_of(r)
        return lo is not None and lo >= c["salary_lower_gte"]
    raise ValueError("unknown condition: %r" % (c))


def eval_item(q):
    e = q["evidence"]
    k = e["kind"]
    if k == "corpus_regex":
        flags = re.I if "i" in (e.get("flags") or "") else 0
        field = e.get("field", "jd")
        n = sum(1 for r in rows if re.search(e["regex"], str(r.get(field) or ""), flags))
        return (n, e["expect"])
    if k == "corpus_field":
        field = e["field"]
        if "equals" in e:
            n = sum(1 for r in rows if str(r.get(field) or "") == e["equals"])
        else:
            n = sum(1 for r in rows if e["contains"] in str(r.get(field) or ""))
        return (n, e["expect"])
    if k == "corpus_filter":
        n = sum(1 for r in rows if all(cond_match(r, c) for c in e["conditions"]))
        return (n, e["expect"])
    if k == "salary_stat":
        lo = [low_of(r) for r in rows if low_of(r) is not None]
        hi = [high_of(r) for r in rows if high_of(r) is not None]
        stat = e["stat"]
        if stat == "lower_median": n = sorted(lo)[len(lo) // 2]
        elif stat == "lower_min": n = min(lo)
        elif stat == "lower_max": n = max(lo)
        elif stat == "lower_ge_50": n = sum(1 for x in lo if x >= 50)
        elif stat == "upper_median": n = sorted(hi)[len(hi) // 2]
        else: raise ValueError(stat)
        return (n, e["expect"])
    if k == "salary_exact":
        n = sum(1 for r in rows if str(r.get("salary") or "") == e["value"])
        return (n, e["expect"])
    if k == "record":
        hits = [r for r in rows if r.get("company") == e["company"] and r.get("title") == e["title"]]
        if len(hits) != 1:
            return ("record", len(hits), 1)
        r = hits[0]
        for f, want in e["fields"].items():
            got = str(r.get(f) or "")
            ok = (want in got) if f == "area" else (got == want)
            if not ok:
                return ("field:" + f, got, want)
        return None
    raise ValueError(k)


rows = json.load(open(DATA, encoding="utf-8"))
ap = argparse.ArgumentParser()
ap.add_argument("--set", default=SET)
args = ap.parse_args()
items = json.load(open(args.set, encoding="utf-8"))["questions"]
print("dataset:", len(rows), "条 | set:", len(items), "题")
fails = 0
for q in items:
    try:
        res = eval_item(q)
    except Exception as ex:
        print("ERROR", q["id"], repr(ex)); fails += 1; continue
    if res is None:
        print("PASS ", q["id"], q["category"])
    elif isinstance(res[0], str):
        if res[0] == "record":
            print("FAIL ", q["id"], "record hits", res[1], "expected 1"); fails += 1
        else:
            print("FAIL ", q["id"], res[0], "got", repr(res[1]), "want", repr(res[2])); fails += 1
    else:
        if res[0] != res[1]:
            print("FAIL ", q["id"], "computed", res[0], "expected", res[1]); fails += 1
        else:
            print("PASS ", q["id"], q["category"])
print("\n%d/%d passed, %d failed" % (len(items) - fails, len(items), fails))
sys.exit(1 if fails else 0)
