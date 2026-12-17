#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""context_pick：按意图与 token 预算拼装上下文。
优先级：问题 > 状态 > 最近轮次 > 简历摘要 > 简历相关段 > JD 要求段 > 检索片段
超预算从低优先级砍；问题与状态永不砍。
"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
STORE = os.path.join(ROOT, "data", "context_store.json")
DIGEST = os.path.join(ROOT, "data", "context_digest.json")

def est_tokens(text):
    return int(len(text or "") * 0.6)

def backend():
    return (os.environ.get("JD_LLM_BACKEND") or "api").strip().lower()

def budget(task):
    table = {
        "local": {"plan": 3000, "answer": 6000, "judge": 4000},
        "api": {"plan": 4000, "answer": 12000, "judge": 6000},
    }
    return table.get(backend(), table["api"]).get(task, 4000)

def load(store=None, digest=None):
    if store is None:
        store = json.load(open(STORE, encoding="utf-8"))
    if digest is None:
        digest = json.load(open(DIGEST, encoding="utf-8"))
    return store, digest

def resume_digest_text(digest):
    return "\n".join("- %s：%s" % (v["title"], v["summary"]) for v in digest.values())

def pick_sections(question, digest, store):
    """按关键词挑 1 到 2 个相关段（全文），否则返回空"""
    q = question or ""
    want = []
    if any(w in q for w in ("技能", "技术栈", "会什么", "掌握")):
        want.append("技术栈")
    if any(w in q for w in ("优势", "亮点")):
        want.append("核心优势")
    if any(w in q for w in ("项目", "做过", "经验", "落地", "交付")):
        want.append("工作经历")
        want.append("项目作品")
        want.append("项目经历")
    if any(w in q for w in ("学历", "学校", "硕士", "本科")):
        want.append("教育背景")
    if any(w in q for w in ("英语", "语言")):
        want.append("语言能力")
    out = []
    for sec in store["sections"]:
        if sec["title"] in want:
            out.append(sec)
        if len(out) >= 2:
            break
    return out

def assemble(task, question, state_text="", history_text="", jd_text="", search_text="", store=None, digest=None):
    """返回 (prompt 文本, tokens, 明细)"""
    store, digest = load(store, digest)
    cap = budget(task)
    parts = []          # (name, text, priority_cut_order)
    parts.append(("问题", "用户问题：%s" % question, 0))
    if state_text:
        parts.append(("状态", "当前状态：%s" % state_text, 0))
    if history_text:
        _h = history_text[-800:] if len(history_text) > 800 else history_text
        parts.append(("最近轮次", "最近对话：%s" % _h, 3))
    if task in ("plan", "answer", "judge"):
        parts.append(("简历摘要", "简历摘要：\n" + resume_digest_text(digest), 2))
    for sec in pick_sections(question, digest, store):
        parts.append((sec["title"], "简历·%s：\n%s" % (sec["title"], sec["text"]), 4))
    if jd_text:
        parts.append(("岗位要求", "岗位要求：\n%s" % jd_text[:2500], 5))
    if search_text:
        parts.append(("检索片段", "检索结果：\n%s" % search_text[:2000], 6))
    # 按优先级装入，超预算砍（问题/状态 priority 0 不砍）
    kept, total, dropped = [], 0, []
    order = sorted(parts, key=lambda x: x[2])
    for name, text, prio in order:
        t = est_tokens(text)
        if total + t <= cap or prio == 0:
            kept.append((name, text, t, prio))
            total += t
        else:
            dropped.append((name, t))
    kept.sort(key=lambda x: x[3])
    body = "\n\n".join(k[1] for k in kept)
    detail = {"budget": cap, "used": total, "kept": [(k[0], k[2]) for k in kept],
              "dropped": dropped, "backend": backend(), "task": task}
    return body, total, detail

if __name__ == "__main__":
    for task in ("plan", "answer", "judge"):
        body, total, detail = assemble(
            task, "推荐最适合我的岗位",
            state_text="目标：找 5 个；偏好：不要产品；已给：3 个",
            history_text="用户：找岗位\n助手：先了解一下方向？",
            jd_text="要求：Python、PyTorch、RAG、Agent；经验 3-5 年；本科",
            search_text="1. 某公司 Agent 工程师 25-40K；2. 某公司 RAG 算法 20-35K",
        )
        print("\n== %s == 预算 %d token | 实际 %d token" % (task, detail["budget"], total))
        print("  保留:", ", ".join("%s(%d)" % (n, t) for n, t in detail["kept"]))
        if detail["dropped"]:
            print("  砍掉:", ", ".join("%s(%d)" % (n, t) for n, t in detail["dropped"]))
