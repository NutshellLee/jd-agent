#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清洗 JD 断字：合并"汉字-换行-汉字"，排除正常段落（标点结尾/数字开头）"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
from config import ROOT

SRC = os.path.join(ROOT, "data", "jd_final_new.json")
OUT = os.path.join(ROOT, "data", "jd_clean_breaks.json")
PUNCT = "。；：！？.!?;:"
pat = re.compile(r'(?<=[\u4e00-\u9fff])\n(?=[\u4e00-\u9fff])')

def should_merge(text, m):
    p = m.start()
    line_start = text.rfind("\n", 0, p) + 1
    prev = text[line_start:p]
    n = m.end()
    line_end = text.find("\n", n)
    nxt = text[n:line_end if line_end != -1 else len(text)]
    if prev and prev[-1] in PUNCT:
        return False
    if nxt and (nxt[0].isdigit() or nxt[0].isascii()):
        return False
    return True

def clean(text):
    out = []
    last = 0
    for m in pat.finditer(text):
        if should_merge(text, m):
            out.append(text[last:m.start()])
            last = m.end()
    out.append(text[last:])
    return "".join(out)

data = json.load(open(SRC, encoding="utf-8"))
changed = 0
for j in data:
    t = j.get("jd")
    if isinstance(t, str):
        c = clean(t)
        if c != t:
            j["jd_clean"] = c
            changed += 1
json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"清洗完成: {changed}/{len(data)} 条有变化 -> {OUT}")

# 抽样对比
shown = 0
for j in data:
    if "jd_clean" in j and shown < 8:
        p = pat.search(j["jd"])
        if p:
            s = max(0, p.start()-8)
            print(f"\n{j.get('company','')} | {j.get('title','')}")
            print("前:", repr(j["jd"][s:p.start()+12]))
            print("后:", repr(j["jd_clean"][s:s+30]))
            shown += 1
