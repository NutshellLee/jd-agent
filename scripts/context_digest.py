#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""context_digest：为简历每段生成一句话摘要，缓存不重复调模型。"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from llm_backend import generate

STORE = os.path.join(ROOT, "data", "context_store.json")
OUT = os.path.join(ROOT, "data", "context_digest.json")
store = json.load(open(STORE, encoding="utf-8"))
digest = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}

force = "--force" in sys.argv
added = 0
for sec in store["sections"]:
    sid = sec["id"]
    if sid in digest and not force:
        continue
    prompt = ("把下面这段简历内容压成一句话摘要（不超过 40 字），只输出摘要：\n\n" + sec["text"][:1200])
    try:
        s = generate(prompt, temperature=0.0, no_thinking=True).strip().replace("\n", " ")[:60]
    except Exception as e:
        s = "（摘要失败：%s）" % str(e)[:30]
    digest[sid] = {"title": sec["title"], "chars": len(sec["text"]), "summary": s}
    added += 1
    print("%s %-6s %s" % (sid, sec["title"], s))
json.dump(digest, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n新增摘要 %d 条，缓存共 %d 条 -> %s" % (added, len(digest), OUT))
