#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查询解析：把否定/模糊查询解析成排除条件（LLM 一次，缓存）"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
CACHE = os.path.join(ROOT, "data", "query_plan_cache.json")
_cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}

PROMPT = """把求职查询解析成结构化条件。只输出 JSON：
{"must": ["查询明确要求必须出现的技术词"], "exclude": ["查询明确不想要的词，比如不要外包→外包；不要求大厂背景→大厂经验"], "soft": ["无法从岗位文本验证的偏好"]}

注意：「不要求大厂背景」的意思是该岗位不要求你有大厂经历，不是公司必须是小公司。
查询：%s
"""

def parse_llm(q):
    if q in _cache:
        return _cache[q]
    try:
        from llm_backend import generate
        raw = generate(PROMPT % q, temperature=0.0, no_thinking=True)
        m = re.search(r"\{.*\}", raw or "", re.S)
        d = json.loads(m.group(0)) if m else {}
    except Exception:
        d = {}
    out = {"must": [str(x) for x in (d.get("must") or [])][:6],
           "exclude": [str(x) for x in (d.get("exclude") or [])][:6],
           "soft": [str(x) for x in (d.get("soft") or [])][:6]}
    _cache[q] = out
    try:
        json.dump(_cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return out
