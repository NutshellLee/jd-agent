#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自然语言更新偏好：规则先匹配，不确定交模型。类别统一用 data/filters.json。"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
FILTERS = {k: v for k, v in json.load(open(os.path.join(ROOT, "data", "filters.json"), encoding="utf-8")).items() if not str(k).startswith("_")}
PREFS = os.path.join(ROOT, "data", "prefs.json")

ALIAS = {"Agent": "智能体", "agent": "智能体", "CV": "视觉", "cv": "视觉", "研究": "算法研究",
         "算法": "算法研究", "ASR": "语音", "TTS": "语音", "LLM": "大模型"}
EXCLUDE_W = ("不要", "不考虑", "排除", "不想", "去掉", "拉黑", "别推", "不做")
RESTORE_W = ("可以看", "加回来", "恢复", "重新考虑", "也可以", "看看也行", "又能投")

def find_cat(text):
    for cat in FILTERS:
        if cat in text:
            return cat
    for alias, cat in ALIAS.items():
        if alias in text:
            return cat
    for cat, words in FILTERS.items():
        if any(w.lower() in text.lower() for w in words if len(w) >= 2):
            return cat
    return None

def model_decide(text):
    from llm_backend import generate
    prompt = ("判断这句话是在「排除某类岗位」还是「恢复某类岗位」，类别只能从 %s 里选。\n"
              "只输出 JSON：{\"action\": \"exclude|restore|none\", \"category\": \"类别或 none\"}\n\n话：%s"
              % ("、".join(FILTERS.keys()), text))
    raw = generate(prompt, temperature=0.0, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None, None
    try:
        d = json.loads(m.group(0))
        return d.get("action"), d.get("category")
    except Exception:
        return None, None

def detect(text):
    cat = find_cat(text)
    if cat and any(w in text for w in RESTORE_W):
        return "restore", cat, "规则"
    if cat and any(w in text for w in EXCLUDE_W):
        return "exclude", cat, "规则"
    action, cat2 = model_decide(text)
    if action in ("exclude", "restore") and cat2 in FILTERS:
        return action, cat2, "模型"
    return None, None, "未识别"

def apply(action, cat):
    prefs = json.load(open(PREFS, encoding="utf-8"))
    exc = prefs.get("exclude_directions") or []
    if action == "exclude" and cat not in exc:
        exc.append(cat)
    if action == "restore" and cat in exc:
        exc.remove(cat)
    prefs["exclude_directions"] = exc
    json.dump(prefs, open(PREFS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return exc

DEF_CUES = ("应该算", "不算", "属于", "归到", "算作", "划到", "不该算", "也算")

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else ""
    if any(c in text for c in DEF_CUES):
        from filters_proposal import make_proposal
        p2 = make_proposal(text)
        if p2:
            print("这是定义变更，不是偏好：%s「%s」%s类别「%s」" % (
                "加入" if p2["op"] == "add" else "移出", p2["word"],
                "到" if p2["op"] == "add" else "从", p2["category"]))
            print("确认后执行：python scripts/filters_proposal.py \"%s\" --yes" % text)
            sys.exit(0)
    action, cat, src = detect(text)
    if not action:
        print("未识别为偏好变更：", text)
    else:
        exc = apply(action, cat)
        print("已%s「%s」（%s判定）。当前排除：%s" % ("排除" if action == "exclude" else "恢复", cat, src, "、".join(exc) or "无"))
