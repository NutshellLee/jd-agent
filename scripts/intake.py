#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""无简历时的追问机制：三问渐进收集，答案落盘，可生成能力事实。
答完第 1 问即可粗算；第 2、3 问逐步变准。
"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
STATE = os.path.join(ROOT, "data", "intake_state.json")
FACTS = os.path.join(ROOT, "data", "intake_facts.json")

QS = [
 "先了解一下：你做什么方向、几年经验？（例：语音或大模型应用，3 年半）",
 "主要技术栈和做过的项目？（例：Python、PyTorch、RAG/Agent、语音服务）",
 "薪资下限和城市？（例：25K，深圳）",
]

DIRS = {"语音": "语音", "ASR": "语音", "TTS": "语音", "唤醒": "语音",
        "Agent": "智能体", "智能体": "智能体", "LangGraph": "智能体",
        "RAG": "RAG", "检索": "RAG", "知识库": "RAG",
        "大模型": "大模型", "LLM": "大模型", "微调": "大模型",
        "视觉": "视觉", "CV": "视觉"}

def _load():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE, encoding="utf-8"))
        except Exception:
            pass
    return None

def _save(s):
    json.dump(s, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def reset():
    try:
        os.remove(STATE)
    except Exception:
        pass
    try:
        os.remove(FACTS)
    except Exception:
        pass

def peek():
    s = _load()
    return bool(s and s.get("step", 0) > 0)

def step(text):
    """返回 {"ask": 问题} 或 {"done": True, "facts_file": 路径, "resume": 合成简历}"""
    if os.path.exists(FACTS) and not any(w in text for w in ("重新填", "换个人", "清空", "重来")):
        try:
            d = json.load(open(FACTS, encoding="utf-8"))
            return {"done": True, "facts_file": FACTS, "resume": d.get("resume"), "facts": d.get("facts")}
        except Exception:
            pass
    s = _load() or {"active": True, "step": 0, "answers": [], "goal": text, "ts": time.time()}
    if s.get("step", 0) == 0 and any(w in text for w in ("用上次", "上次的", "保存的", "原来那份")):
        reset()
        return {"bypass": True}
    if s.get("step", 0) > 0:
        s["answers"].append(text.strip())
    s["step"] = s.get("step", 0) + 1
    if s["step"] <= len(QS):
        _save(s)
        idx = min(s["step"] - 1, len(QS) - 1)
        return {"ask": QS[idx] if s["step"] - 1 < len(QS) else QS[-1],
                "answered": len(s["answers"])}
    facts, resume = _build(s["answers"])
    json.dump({"facts": facts, "answers": s["answers"], "resume": resume}, open(FACTS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _save({**s, "step": 0, "active": False})
    return {"done": True, "facts_file": FACTS, "resume": resume, "facts": facts}

def _build(answers):
    """把三问答案变成能力事实：优先模型抽取，失败回落规则"""
    text_all = "\n".join(answers)
    try:
        from llm_backend import generate
        import re as _re
        prompt = ("把这段求职者自述抽成能力事实，每条要能回溯到自述原文。只输出 JSON："
                  "{\"facts\": [{\"skill\": \"不超过8字\", \"evidence\": \"自述原文依据，不超过30字\", \"level\": \"强|中|弱\"}]}\n\n自述：\n" + text_all[:2000])
        raw = generate(prompt, temperature=0.0, no_thinking=True)
        m = _re.search(r"\{.*\}", raw or "", _re.S)
        if m:
            d = json.loads(m.group(0))
            got = [f for f in (d.get("facts") or []) if f.get("skill")]
            if got:
                resume = "无简历，以下为用户自述：\n" + "\n".join("- " + a for a in answers)
                return got[:30], resume
    except Exception:
        pass
    facts = []
    text = " ".join(answers)
    m = re.search(r"(\d+(?:\.\d+)?)\s*年", text)
    if m:
        facts.append({"skill": "工作经验", "evidence": "自述 %s 年" % m.group(1), "level": "中"})
    seen = set()
    low = text.lower()
    for kw, cat in DIRS.items():
        if kw.lower() in low and cat not in seen:
            seen.add(cat)
            facts.append({"skill": cat, "evidence": "自述方向：%s" % kw, "level": "中"})
    for tok in re.split(r"[、,，;；/\s]+", text):
        tok = tok.strip()
        if 2 <= len(tok) <= 12 and re.match(r"^[A-Za-z+#.+]+$", tok):
            key = tok.lower()
            if key in seen:
                continue
            seen.add(key)
            facts.append({"skill": tok, "evidence": "自述技术栈", "level": "中"})
    resume = "无简历，以下为用户自述：\n" + "\n".join("- " + a for a in answers)
    return facts, resume

if __name__ == "__main__":
    print(json.dumps(step(sys.argv[1] if len(sys.argv) > 1 else ""), ensure_ascii=False, indent=1))
