#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""简历 → 岗位匹配报告（确定性打分，不调用大模型）。

用法:
  python scripts/match_report.py --resume "简历.docx"
  python scripts/match_report.py --text "简历全文..." --top 20
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT
import numpy as np
from agent import tool_parse_resume
from embedder import encode

DATA = os.path.join(ROOT, "data")
REPORT_DIR = os.path.join(ROOT, "reports")
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs_final.json"), encoding="utf-8"))
meta = json.load(open(os.path.join(DATA, "jd_final_new.json"), encoding="utf-8"))
meta_by_url = {m.get("url"): m for m in meta}
V = np.load(os.path.join(ROOT, "index", "jd_emb_qwen.npy" if True else "jd_emb_bge.npy"))

from skills import SKILLS

EXP_RE = re.compile(r"(\d+(?:\.\d+)?)\s*年")

def _idf_table():
    df = {s: 0 for s in SKILLS}
    for d in docs:
        txt = (d.get("company", "") + " " + d.get("title", "") + " " + (d.get("jd") or "")).lower()
        for s in SKILLS:
            if s.lower() in txt:
                df[s] += 1
    n = len(docs)
    return {s: (n / max(1, df[s])) for s in SKILLS}

IDF = _idf_table()

ROLE_WORDS = ("语音", "ASR", "TTS", "算法", "Agent", "智能体", "大模型", "LLM", "RAG", "应用开发", "AI 应用")
PM_WORDS = ("产品经理", "产品负责人", "产品总监", "产品专家")
TEACH_WORDS = ("讲师", "导师", "培训", "教师", "教练")


def skills_in(text):
    t = text.lower()
    return {s for s in SKILLS if s.lower() in t}


def exp_range(s):
    s = str(s or "")
    if "不限" in s:
        return (0, 99)
    if "应届" in s or "在校" in s:
        return (0, 2)
    m = re.search(r"(\d+)\s*-\s*(\d+)\s*年", s)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    m = re.search(r"(\d+)\s*年\s*以内", s)
    if m:
        return (0, int(m.group(1)))
    m = re.search(r"(\d+)\s*年以上", s)
    if m:
        return (int(m.group(1)), 99)
    return (None, None)


def parse_salary(s):
    m = re.match(r"(\d+)-(\d+)K", str(s or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def render_terminal(top, rs, years, n_rows, n_docs):
    """终端里用表格和颜色展示报告；非交互或没装 rich 就跳过。"""
    try:
        import sys as _sys
        if not _sys.stdout.isatty():
            return
        from rich.console import Console
        from rich.table import Table
        from rich.panel import Panel
        from rich.text import Text

        c = Console()
        c.print(Panel.fit(
            Text("简历 → 岗位匹配报告", style="bold #7ee787"),
            subtitle="技能 %d 项 · %.1f 年经验 · %d/%d 岗位通过筛选" % (len(rs), years, n_rows, n_docs),
            border_style="#3d444d"))
        table = Table(show_header=True, header_style="bold #79c0ff", border_style="#3d444d")
        for col, just in [("#", "right"), ("公司", "left"), ("岗位", "left"), ("薪资", "right"),
                          ("经验", "left"), ("学历", "left"), ("区域", "left"), ("匹配分", "right")]:
            table.add_column(col, justify=just)
        for i, r in enumerate(top, 1):
            score_style = "bold #7ee787" if r["score"] >= 0.8 else ("#ffa657" if r["score"] >= 0.7 else "#8b949e")
            table.add_row(str(i), r["company"], r["title"], r["salary"] or "-", r["exp"] or "-",
                          r["edu"] or "-", r["area"] or "-", Text("%.3f" % r["score"], style=score_style))
        c.print(table)
        c.print(Text("前 5 个：匹配技能 / 缺口技能", style="bold #7ee787"))
        for i, r in enumerate(top[:5], 1):
            c.print(Text("%d. %s | %s" % (i, r["company"], r["title"]), style="bold #c9d1d9"))
            matched = Text("   匹配 ", style="#6e7781")
            matched.append("、".join(r["matched"]) or "无", style="#7ee787")
            miss = Text("   缺口 ", style="#6e7781")
            miss.append("、".join(r["missing"]) or "无", style="#ffa657")
            c.print(matched)
            c.print(miss)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", default="")
    ap.add_argument("--text", default="")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    if a.resume:
        r = tool_parse_resume(a.resume)
        if "error" in r:
            print("简历解析失败:", r["error"])
            sys.exit(1)
        resume = r["text"]
    else:
        resume = a.text
    if not resume.strip():
        print("没有简历内容")
        sys.exit(1)

    t0 = time.time()
    rs = skills_in(resume)
    years = max([float(x) for x in EXP_RE.findall(resume)] or [0])

    qv = encode([resume[:1500]], is_query=True)[0]
    sem = V @ qv

    rows = []
    for i, d in enumerate(docs):
        m = meta_by_url.get(d.get("url"), {})
        lo, hi = exp_range(m.get("exp"))
        exp_ok = (lo is None) or (lo <= years + 1 <= hi) or (lo <= years <= hi)
        if not exp_ok:
            continue
        jd_skills = skills_in((m.get("jd") or "") + " " + (m.get("title") or ""))
        if not jd_skills:
            continue
        matched = jd_skills & rs
        missing = jd_skills - rs
        denom = sum(IDF[s] for s in jd_skills) or 1.0
        cov = sum(IDF[s] for s in matched) / denom
        title = str(m.get("title") or "")
        role_bonus = 0.0
        if any(w in title for w in ROLE_WORDS):
            role_bonus = 0.1
        if any(w in title for w in PM_WORDS) and not any(w in resume for w in ("产品经理", "产品负责人")):
            role_bonus = -0.35
        if any(w in title for w in TEACH_WORDS):
            role_bonus -= 0.3
        if "兼职" in title or "实习" in title:
            role_bonus -= 0.2
        score = 0.6 * cov + 0.3 * float(sem[i]) + role_bonus
        rows.append({"url": d.get("url"), "company": m.get("company"), "title": m.get("title"),
                     "salary": m.get("salary"), "exp": m.get("exp"), "edu": m.get("edu"),
                     "area": m.get("area"), "score": round(score, 3), "cov": round(cov, 2),
                     "matched": sorted(matched), "missing": sorted(missing)[:6],
                     "jd": (m.get("jd") or "")[:400]})
    rows.sort(key=lambda x: -x["score"])
    top = rows[:a.top]

    sal = [parse_salary(r["salary"])[0] for r in top if parse_salary(r["salary"])[0]]
    sal_all = [parse_salary(meta_by_url.get(d.get("url"), {}).get("salary"))[0] for d in docs[:]]
    sal_all = [x for x in sal_all if x]

    lines = []
    lines.append("# 岗位匹配报告")
    lines.append("")
    lines.append("- 生成时间：%s" % time.strftime("%Y-%m-%d %H:%M"))
    lines.append("- 简历技能：%s" % "、".join(sorted(rs)[:30]))
    lines.append("- 工作年限：%.1f 年" % years)
    lines.append("- 通过经验筛选的岗位：%d / %d" % (len(rows), len(docs)))
    if sal:
        lines.append("- 前 %d 名薪资下限：中位 %dK，范围 %d-%dK" % (len(top), int(np.median(sal)), min(sal), max(sal)))
    lines.append("")
    lines.append("## 前 %d 名" % len(top))
    lines.append("")
    lines.append("| # | 公司 | 岗位 | 薪资 | 经验 | 学历 | 区域 | 匹配分 | 技能覆盖 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(top, 1):
        lines.append("| %d | %s | %s | %s | %s | %s | %s | %.3f | %d%% |" % (
            i, r["company"], r["title"], r["salary"], r["exp"], r["edu"], r["area"], r["score"], round(r["cov"] * 100)))
    lines.append("")
    lines.append("## 投递建议")
    lines.append("")
    lines.append("按匹配分排序先投前 5：技能覆盖高、经验对得上；缺口集中在中位数的岗位可以放到第二轮。")
    lines.append("")
    lines.append("## 前 5 个详细分析")
    lines.append("")
    for i, r in enumerate(top[:5], 1):
        lines.append("### %d. %s | %s（%s）" % (i, r["company"], r["title"], r["salary"]))
        lines.append("")
        lines.append("- 匹配技能：%s" % ("、".join(r["matched"]) or "无"))
        lines.append("- 缺口技能：%s" % ("、".join(r["missing"]) or "无"))
        lines.append("- JD 摘要：%s" % r["jd"].replace("\n", " ")[:160])
        lines.append("")
    text = "\n".join(lines)

    os.makedirs(REPORT_DIR, exist_ok=True)
    out = a.out or os.path.join(REPORT_DIR, "match_%s.md" % time.strftime("%Y%m%d_%H%M"))
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    from ui import print_logo
    print_logo()
    render_terminal(top, rs, years, len(rows), len(docs))
    if not sys.stdout.isatty():
        print(text)
    print("\n报告已写入: %s（%.1f 秒）" % (out, time.time() - t0))


if __name__ == "__main__":
    main()
