#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Agent 循环版：目标 -> 循环(算差距 -> 判够不够 -> 放宽) -> 输出
判据与放宽规则全部写死，不交给模型决定。
"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
CACHE = os.path.join(ROOT, "data", "jd_struct_cache.json")
LOG = os.path.join(ROOT, "data", "agent_loop_log.jsonl")

cache = json.load(open(CACHE, encoding="utf-8"))
ms = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}
PREFS = json.load(open(os.path.join(ROOT, "data", "prefs.json"), encoding="utf-8"))
_EXCL = set(json.loads(os.environ.get("GOAL_EXCLUDE") or "[]"))
cands = [j for j in JOBS.values() if (j.get("jd") or "").strip() and j.get("url") not in _EXCL]
_facts_env = os.environ.get("GOAL_FACTS_FILE")
if _facts_env and os.path.exists(_facts_env):
    facts = (json.load(open(_facts_env, encoding="utf-8")) or {}).get("facts") or []
else:
    facts = (cache.get("resume") or {}).get("facts") or []
print("缓存岗位:", sum(1 for k, v in cache.items() if k != "resume" and v), "| 简历事实:", len(facts))
SKILL_LV = json.load(open(os.path.join(ROOT, "data", "jd_skill_level.json"), encoding="utf-8"))
LV_W = {"了解": 0.3, "熟悉": 0.6, "精通": 0.9, "负责": 1.0}

def has_skill(a, b):
    a, b = str(a).lower(), str(b).lower()
    return a and b and (a in b or b in a)

def level(skill):
    best = 0.0
    for f in facts:
        if has_skill(f.get("skill"), skill) or has_skill(skill, f.get("skill")):
            best = max(best, {"强": 1.0, "中": 0.6, "弱": 0.3}.get(f.get("level"), 0.3))
    return best

def sal_low(s):
    m = re.match(r"(\d+)-(\d+)K", s or "")
    return int(m.group(1)) if m else None

FILTERS = {k: v for k, v in json.load(open(os.path.join(ROOT, "data", "filters.json"), encoding="utf-8")).items() if not str(k).startswith("_")}

def domain_penalty(title, req):
    """类别判定统一走 data/filters.json 的 11 个类别，不再自造标签"""
    blob = (str(title) + " " + " ".join(req)).lower()
    for cat, words in FILTERS.items():
        if any(str(w).lower() in blob for w in words):
            pen = (PREFS.get("category_penalty") or {}).get(cat, 0.0)
            return pen, cat
    return 0.10, ""

def user_level():
    """用户职级：环境变量或简历事实里的年限推算，0 实习/应届 1 初级 2 中级 3 高级 4 专家"""
    y = os.environ.get("GOAL_USER_YEARS")
    if y:
        yrs = float(y)
    else:
        yrs = 3.5
        for f in facts:
            m = re.search(r"(\d+(?:\.\d+)?)\s*年", str(f.get("evidence") or ""))
            if m:
                yrs = float(m.group(1)); break
    if yrs < 1: return 0, "实习/应届"
    if yrs < 2: return 1, "初级"
    if yrs < 4: return 2, "中级"
    if yrs < 8: return 3, "高级"
    return 4, "专家"

def job_level(exp, title, jd):
    t = str(title or "")
    if any(w in t for w in ("实习", "应届", "校招")): return 0, "实习/应届"
    if any(w in t for w in ("专家", "负责人", "总监", "科学家", "架构师")): return 4, "专家"
    lv = None
    m = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", str(exp or ""))
    if m:
        a = int(m.group(1))
        lv = 0 if a < 1 else (1 if a <= 1 else (2 if a <= 3 else (3 if a <= 5 else 4)))
    if "高级" in t and (lv is None or lv < 3): lv = 3
    return lv, {0:"实习/应届",1:"初级",2:"中级",3:"高级",4:"专家"}.get(lv, "未标")

def job_nature(title, jd):
    blob = str(title or "") + " " + str(jd or "")
    for w in ("实习", "外包", "驻场", "兼职"):
        if w in blob: return 0.30, w
    return 0.0, "正式"

USER_LEVEL = user_level()

def compute(state):
    if _os.environ.get("JD_FORCE_ERR") == "1":
        raise RuntimeError("simulated tool failure")
    rows = []
    for c in cands:
        st = cache.get(c.get("url"))
        if not st or not st.get("skills"):
            continue
        jd = (JOBS.get(c.get("url")) or {}).get("jd") or ""
        if not st.get("skills"):
            continue
        u_lv, u_label = USER_LEVEL
        j_lv, j_label = job_level(c.get("exp"), c.get("title"), jd)
        level_pen = 0.0 if j_lv is None else min(0.30, abs(u_lv - j_lv) * 0.10)
        nature_pen, nature = job_nature(c.get("title"), jd)
        if "深圳" not in str(c.get("area") or "") and c.get("area") and state["city_only"]:
            continue
        sl = sal_low(c.get("salary"))
        if sl is not None and sl < state["salary_min"]:
            continue
        req = st["skills"][:8]
        req_lv = {}
        w = len(req) or 1
        got = sum(level(s) for s in req) / w
        d_pen, d_label = domain_penalty(c.get("title"), req)
        _jd_len = len(str((JOBS.get(c.get("url")) or {}).get("jd") or ""))
        if _jd_len < 50:
            info_pen, info_note = 0.35, "JD信息严重不足"
        elif _jd_len < 150:
            info_pen, info_note = 0.25, "JD信息偏少"
        elif _jd_len < 300:
            info_pen, info_note = 0.10, "JD信息较少"
        else:
            info_pen, info_note = 0.0, ""
        if d_label in PREFS.get("exclude_directions", []):
            continue
        pen_total = min(0.9, level_pen + d_pen + info_pen + nature_pen)
        gap = 1 - got
        _title = str(c.get("title") or "")
        _is_low = (st.get("type") in PREFS.get("deprioritize_types", [])) or any(w in _title for w in PREFS.get("deprioritize_title_words", []))
        _gt = str(state.get("goal_text") or "")
        _said = any(w in _gt for w in ("不要", "排除", "不选")) and any(x in _gt for x in ("产品", "测试", "运维", "售前", "销售"))
        if _said and _is_low:
            continue
        depen = PREFS.get("deprioritize_penalty", 0.15) if _is_low else 0.0
        rows.append({"url": c.get("url"), "company": c.get("company"), "title": c.get("title"), "salary": c.get("salary"),
                     "exp": c.get("exp"), "area": c.get("area"), "type": st.get("type"),
                     "gap": round(gap + pen_total + depen, 3), "missing": [s for s in req if level(s) == 0],
                     "domain": d_label, "dom_pen": d_pen, "cov": round(got, 3), "reqn": len(req), "info": info_note, "level": j_label, "nature": nature, "level_pen": level_pen, "nature_pen": nature_pen})
    rows.sort(key=lambda x: x["gap"])
    return rows

def log(rec):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

import os as _os
goal = {"goal_text": _os.environ.get("GOAL_TEXT") or "找差距小的岗位",
        "target": int(_os.environ.get("GOAL_TARGET", "5")),
        "max_gap": float(_os.environ.get("GOAL_GAP", "0.6")),
        "city_only": True,
        "salary_min": int(_os.environ.get("GOAL_SALARY", "25")),
        "exclude_noneng": True}
state = dict(goal)
print("\n目标：找 %d 个差距 < %.2f 的岗位，深圳、薪资 >= %dK、排除产品/测试/运维" % (
    goal["target"], goal["max_gap"], goal["salary_min"]))

final = []
strict = []
relaxed = []
try:
    t0 = time.time()
    rows = compute(state)
except Exception as _e:
    print("工具异常：%s" % str(_e)[:120])
    rows = []
tgt = state["target"]
strict = [r for r in rows if r["gap"] < state["max_gap"]]
if os.environ.get("GOAL_MORE") == "1":
    final = rows[:tgt]
    relaxed = final
    strict = []
else:
    final = strict[:tgt]
    if len(final) < tgt:
        seen = {r.get("url") for r in final}
        for r in rows:
            if len(final) >= tgt:
                break
            if r.get("url") in seen or r["gap"] < state["max_gap"]:
                continue
            relaxed.append(r)
            final.append(r)
log({"action": "single_pass", "candidates": len(rows), "strict": len(strict),
     "relaxed": len(relaxed), "output": len(final)})
print("\n== 结果 ==")
print("严格达标（差距 < %.2f）：%d 个" % (state["max_gap"], len(strict)))
for r in strict:
    r["tier"] = "strict"
    print("  %.3f | %s | %s | %s" % (r["gap"], r["company"], r["title"], r["salary"]))
if relaxed:
    print("\n放宽纳入（按排名顺延）：%d 个" % len(relaxed))
    for r in relaxed:
        r["tier"] = "relaxed"
        print("  %.3f | %s | %s | %s" % (r["gap"], r["company"], r["title"], r["salary"]))
if not final:
    print("\n== 边界报告 ==")
    print("没有可推荐的结果（条件过严或工具异常）。")



try:
    _out = final
    json.dump([{"url": r.get("url"), "company": r.get("company"), "title": r.get("title"), "gap": r.get("gap"),
                "domain": r.get("domain"), "salary": r.get("salary"), "cov": r.get("cov"),
                "dom_pen": r.get("dom_pen"), "exp_pen": r.get("exp_pen"), "tier": r.get("tier", "strict"),
                "missing": r.get("missing")} for r in _out],
              open(os.path.join(ROOT, "data", "agent_loop_last.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
except Exception:
    pass
