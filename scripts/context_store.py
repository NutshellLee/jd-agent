#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""context_store：简历按段切分落盘，每段带 id。JD 原文不另存。"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
SRC = os.path.join(ROOT, "data", "resume_text.txt")
OUT = os.path.join(ROOT, "data", "context_store.json")

HEADERS = ("个人优势", "核心优势", "基本信息", "教育背景", "技术栈", "技能", "工作经历", "项目经历",
           "项目作品", "实习经历", "语言能力", "其他", "荣誉", "证书")

def split_sections(text):
    lines = [l.rstrip() for l in text.splitlines()]
    sections, cur = [], {"title": "概述", "lines": []}
    for ln in lines:
        s = ln.strip().lstrip("•·-").strip()
        if s in HEADERS or (len(s) <= 8 and s in HEADERS):
            if cur["lines"]:
                sections.append(cur)
            cur = {"title": s, "lines": []}
        else:
            if ln.strip():
                cur["lines"].append(ln.strip())
    if cur["lines"]:
        sections.append(cur)
    out = []
    for i, sec in enumerate(sections, 1):
        body = "\n".join(sec["lines"]).strip()
        if len(body) < 10:
            continue
        out.append({"id": "resume%02d" % i, "title": sec["title"], "text": body})
    return out

if __name__ == "__main__":
    text = open(SRC, encoding="utf-8").read()
    secs = split_sections(text)
    data = {"updated": time.strftime("%Y-%m-%d %H:%M:%S"), "source": "data/resume_text.txt", "sections": secs}
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("分段 %d 个，写入 %s" % (len(secs), OUT))
    for s in secs:
        print("  %-8s %-10s %4d 字 | %s" % (s["id"], s["title"], len(s["text"]),
                                             s["text"][:40].replace("\n", " ")))
