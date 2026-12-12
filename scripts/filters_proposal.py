#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定义变更提案：用户说「X 应该算 Y」「X 不算 Y」时，生成词表修改建议。
默认只提案不写；加 --yes 才落盘，并记 data/filters_changelog.jsonl。
"""
import io, json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
FP = os.path.join(ROOT, "data", "filters.json")
LOG = os.path.join(ROOT, "data", "filters_changelog.jsonl")
RAW = json.load(open(FP, encoding="utf-8"))
FILTERS = {k: v for k, v in RAW.items() if not str(k).startswith("_")}

ADD_CUES = ("应该算", "算作", "属于", "归到", "划到", "也算")
REMOVE_CUES = ("不算", "不属于", "别算", "要去掉", "不该算")

def make_proposal(text):
    hit_add = next((c for c in ADD_CUES if c in text), None)
    hit_rm = next((c for c in REMOVE_CUES if c in text), None)
    if not hit_add and not hit_rm:
        return None
    cue = hit_add or hit_rm
    op = "add" if hit_add else "remove"
    left, right = text.split(cue, 1)
    cat = next((c for c in FILTERS if c in right), None)
    word = left.strip()[-8:].strip("，。 、「」")
    if not cat or not word:
        return None
    return {"op": op, "category": cat, "word": word, "cue": cue,
            "utterance": text, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}

def apply(p):
    d = json.load(open(FP, encoding="utf-8"))
    lst = d.get(p["category"]) or []
    if p["op"] == "add" and p["word"] not in lst:
        lst.append(p["word"])
    if p["op"] == "remove" and p["word"] in lst:
        lst.remove(p["word"])
    d[p["category"]] = lst
    json.dump(d, open(FP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({**p, "applied": True}, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    yes = "--yes" in sys.argv
    text = args[0] if args else ""
    p = make_proposal(text)
    if not p:
        print("没识别成定义变更（需要「X 应该算 Y」或「X 不算 Y」这种句式）")
        sys.exit(0)
    print("提案：%s「%s」%s 类别「%s」" % (
        "加入" if p["op"] == "add" else "移出", p["word"],
        "到" if p["op"] == "add" else "从", p["category"]))
    print("依据：你说「%s」" % text)
    if yes:
        apply(p)
        print("已写入 data/filters.json，并记入 data/filters_changelog.jsonl")
    else:
        print("未写入。确认后加 --yes 再跑一次。")
