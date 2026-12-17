#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""resume_context：按简历内容生成并缓存分段与摘要，供 context_pick 使用。"""
import hashlib, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from context_store import split_sections
from context_digest import build_digest
from llm_backend import generate

CACHE_DIR = os.path.join(ROOT, "data", "context_cache")
CACHE_VERSION = "v3"   # 切段规则或摘要提示词一变就改它，旧缓存自然失效


def key_of(resume_text):
    return hashlib.md5((CACHE_VERSION + "\n" + resume_text).encode("utf-8")).hexdigest()


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _sections_from_bounds(lines, arr):
    """校验模型给的边界：覆盖 1..n、不重、不漏、不乱序；通过才切原文。"""
    if not isinstance(arr, list) or not arr:
        return None
    items = []
    for x in arr:
        if not isinstance(x, dict):
            return None
        title = x.get("title")
        s, e = x.get("start_line"), x.get("end_line")
        if not title or not isinstance(s, int) or not isinstance(e, int):
            return None
        if s < 1 or e > len(lines) or s > e:
            return None
        items.append((title, s, e))
    items.sort(key=lambda t: t[1])
    cur = 1
    for title, s, e in items:
        if s != cur:
            return None
        cur = e + 1
    if cur != len(lines) + 1:
        return None
    out = []
    for i, (title, s, e) in enumerate(items, 1):
        body = lines[s - 1:e]
        if body and body[0].strip() == title.strip():
            body = body[1:]
        text = "\n".join(body).strip()
        if len(text) < 10:
            continue
        out.append({"id": "resume%02d" % i, "title": title, "text": text})
    return out or None


def llm_split_sections(resume_text):
    lines = resume_text.splitlines()
    numbered = "\n".join("%d: %s" % (i + 1, l) for i, l in enumerate(lines))
    prompt = ("下面是一份简历，每行前面标了行号。请把它按板块切成若干段：判断每个板块的标题和它包含的行范围。"
              "只输出 JSON 数组，每项 {\"title\": 标题, \"start_line\": 起始行号, \"end_line\": 结束行号}，"
              "行号从 1 开始，必须覆盖全部行、不重叠、不改写内容。只输出 JSON，不要解释。\n\n" + numbered)
    try:
        raw = generate(prompt, temperature=0.0, no_thinking=True)
        m = re.search(r"\[.*\]", raw or "", re.S)
        if not m:
            return None
        arr = json.loads(m.group(0))
        return _sections_from_bounds(lines, arr)
    except Exception:
        return None


def get_resume_context(resume_text):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, key_of(resume_text) + ".json")
    data = None
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = None
    if data is None:
        sections = llm_split_sections(resume_text) or split_sections(resume_text)
        data = {"sections": sections, "digest": {}, "chars": len(resume_text)}
    missing = [s["id"] for s in data.get("sections", []) if s["id"] not in (data.get("digest") or {})]
    if missing:
        digest, _ = build_digest({"sections": data["sections"]}, data.get("digest") or {})
        data["digest"] = digest
        _save(path, data)
    return data
