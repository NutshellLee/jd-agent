#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""结构化切片：按职责/要求/加分/公司切分 JD，输出 chunks.json"""
import json, re

import os
from config import ROOT
SRC = os.path.join(ROOT, "data", "jd_final_new.json")
OUT = os.path.join(ROOT, "data", "chunks.json")

TITLE = r"(岗位职责|工作职责|工作内容|职位描述|岗位描述|职责描述|任职要求|岗位要求|任职资格|任职条件|职位要求|任职资质|任职需求|岗位需求|加分项|优先考虑|优先条件|加分条件|公司介绍|团队介绍|关于我们)"
SECTIONS = [
    ("职责", r"(岗位职责|工作职责|工作内容|职位描述|岗位描述|职责描述)"),
    ("要求", r"(任职要求|岗位要求|任职资格|任职条件|职位要求|任职资质|任职需求|岗位需求)"),
    ("加分", r"(加分项|优先考虑|优先条件|加分条件)"),
    ("公司", r"(公司介绍|团队介绍|关于我们)"),
]
MAX_LEN = 800
MIN_LEN = 10

def hard_split(text, max_len=MAX_LEN):
    # 单句超长时按逗号/顿号硬切
    if len(text) <= max_len:
        return [text]
    out, cur = [], ""
    for p in re.split(r"(?<=[，,、；;])", text):
        if len(cur) + len(p) <= max_len:
            cur += p
        else:
            if cur.strip(): out.append(cur.strip())
            cur = p
    if cur.strip(): out.append(cur.strip())
    return out

def split_sentences(text, max_len=MAX_LEN):
    parts = re.split(r"(?<=[。；;\n])", text)
    chunks, cur = [], ""
    for p in parts:
        if len(cur) + len(p) <= max_len:
            cur += p
        else:
            if cur.strip():
                chunks.extend(hard_split(cur.strip(), max_len))
            cur = p
    if cur.strip():
        chunks.extend(hard_split(cur.strip(), max_len))
    return chunks or [text]

def split_jd(text):
    marks = []
    for name, pat in SECTIONS:
        for m in re.finditer(pat, text):
            marks.append((m.start(), name))
    marks.sort()
    if not marks:
        return [("正文", c) for c in split_sentences(text)]
    chunks = []
    first = marks[0][0]
    if first > 0:
        head = text[:first].strip()
        if head: chunks.append(("职责", head))
    for i, (pos, name) in enumerate(marks):
        end = marks[i+1][0] if i+1 < len(marks) else len(text)
        seg = text[pos:end].strip()
        seg = re.sub(r"^" + TITLE + r"[：:\s]*", "", seg).strip()
        if not seg: continue
        if len(seg) > MAX_LEN:
            for c in split_sentences(seg):
                chunks.append((name, c))
        else:
            chunks.append((name, seg))
    return chunks

jobs = json.load(open(SRC, encoding="utf-8"))
out, stats = [], {"职责":0,"要求":0,"加分":0,"公司":0,"正文":0}
for j in jobs:
    jd = (j.get("jd") or "").strip()
    if not jd: continue
    for i, (section, text) in enumerate(split_jd(jd)):
        text = text.strip()
        if len(text) < MIN_LEN: continue
        if len(text) > MAX_LEN:
            pieces = [text[k:k+MAX_LEN] for k in range(0, len(text), MAX_LEN)]
            for pi, piece in enumerate(pieces):
                if len(piece) < MIN_LEN: continue
                out.append({
                    "job_id": j.get("url"), "company": j.get("company"),
                    "title": j.get("title"), "salary": j.get("salary"),
                    "area": j.get("area"), "exp": j.get("exp"), "edu": j.get("edu"),
                    "section": section, "text": piece, "position": i * 10 + pi,
                })
                stats[section] += 1
            continue
        out.append({
            "job_id": j.get("url"), "company": j.get("company"),
            "title": j.get("title"), "salary": j.get("salary"),
            "area": j.get("area"), "exp": j.get("exp"), "edu": j.get("edu"),
            "section": section, "text": text, "position": i,
        })
        stats[section] += 1
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("chunks:", len(out))
print("分布:", stats)
lens = sorted(len(c["text"]) for c in out)
print("chunk 长度: min", lens[0], "中位", lens[len(lens)//2], "p90", lens[int(len(lens)*0.9)], "max", lens[-1])
