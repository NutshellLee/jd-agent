#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对话入口：用户只说一句话，内部处理路由、澄清、放宽、边界。
用法：
  python scripts/chat_agent.py           交互
  python scripts/chat_agent.py --demo    跑固定对话（回归用）
  python scripts/chat_agent.py --debug   打印内部路由与阈值
"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
STATE_FILE = os.path.join(ROOT, "data", "chat_state.json")
DEBUG = "--debug" in sys.argv

cache = json.load(open(os.path.join(ROOT, "data", "jd_struct_cache.json"), encoding="utf-8"))
ms = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}
facts = (cache.get("resume") or {}).get("facts") or []

BASE_GAP = 0.6          # 首轮标准，内部常量
MAX_SHOW = 5

def lv(skill):
    best = 0.0
    for f in facts:
        a, b = str(f.get("skill")).lower(), str(skill).lower()
        if a in b or b in a:
            best = max(best, {"强": 1.0, "中": 0.6, "弱": 0.3}.get(f.get("level"), 0.3))
    return best

def build():
    rows = []
    for c in ms["jobs"]:
        st = cache.get(c.get("url"))
        if not st or not st.get("skills"):
            continue
        jd = (JOBS.get(c.get("url")) or {}).get("jd") or ""
        req = st["skills"][:8]
        if len(jd) < 150 or len(req) < 3:
            continue
        gap = 1 - sum(lv(s) for s in req) / len(req)
        em = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", c.get("exp") or "")
        if em and not (int(em.group(1)) <= 4 and 3.5 <= int(em.group(2))):
            gap += 0.15
        rows.append({"company": c.get("company"), "title": c.get("title"), "salary": c.get("salary"),
                     "exp": c.get("exp"), "url": c.get("url"), "gap": round(gap, 3),
                     "missing": [s for s in req if lv(s) == 0], "reqn": len(req)})
    rows.sort(key=lambda x: x["gap"])
    return rows

ALL = build()
state = {"goal": "", "gap": BASE_GAP, "given": [], "salary_min": None, "pending": None, "relaxed": 0}
if os.path.exists(STATE_FILE) and "--fresh" not in sys.argv:
    try:
        s = json.load(open(STATE_FILE, encoding="utf-8"))
        state.update({"goal": s.get("goal", ""), "gap": s.get("gap", BASE_GAP),
                      "given": s.get("given", []), "salary_min": s.get("salary_min"),
                      "relaxed": s.get("relaxed", 0)})
    except Exception:
        pass

def save():
    json.dump({"goal": state["goal"], "gap": state["gap"], "salary_min": state["salary_min"],
               "given": [{"url": g.get("url"), "company": g.get("company"), "title": g.get("title"),
                          "salary": g.get("salary"), "gap": g.get("gap")} for g in state["given"]],
               "relaxed": state["relaxed"]},
              open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def sal_ok(r):
    if not state["salary_min"]:
        return True
    m = re.match(r"(\d+)-", str(r.get("salary") or ""))
    return bool(m) and int(m.group(1)) >= state["salary_min"]

def query():
    have = {g.get("url") for g in state["given"]}
    return [r for r in ALL if r["gap"] < state["gap"] and sal_ok(r) and r.get("url") not in have]

def human_grade(r):
    if r["gap"] < 0.55 and len(r["missing"]) <= 2:
        return "比较稳"
    if r["gap"] < 0.7:
        return "把握一般，缺 %d 项" % len(r["missing"])
    return "差距较大，缺 %d 项" % len(r["missing"])

def show(rows, widened=False):
    for r in rows:
        tag = "（放宽后纳入，原差距 %.2f）" % r["gap"] if widened else ""
        print("  · %s｜%s｜%s%s" % (r["company"], r["title"], r["salary"] or "面议", tag))
        print("    缺：%s；%s" % ("、".join(r["missing"][:4]) or "无", human_grade(r)))

def route(text):
    if any(w in text for w in ("投递", "帮我投", "投一下", "投简历", "面试", "谈薪", "offer", "内推",
                                "背调", "值得去", "裁员", "要不要去")):
        return "boundary"
    if re.search(r"第\s*\d+\s*个|展开", text):
        return "detail"
    if any(w in text for w in ("再来", "还有", "继续", "别的", "更多", "放宽", "多给")):
        return "more"
    if any(w in text for w in ("几家", "多少个", "多少家", "几个", "数量", "一共")):
        return "count"
    if any(w in text for w in ("不要", "不考虑", "排除", "可以看", "加回来", "应该算", "不算")):
        return "pref"
    return "goal"

def ask(text):
    tool = route(text)
    if DEBUG:
        print("  [debug] 路由=%s 阈值=%.2f" % (tool, state["gap"]))
    if tool == "boundary":
        return "这类我做不了：投递、面试、谈薪、公司内情都不处理。我只负责按简历找岗位、算差距、给推荐。"
    if tool == "detail":
        m = re.search(r"第\s*(\d+)\s*个", text)
        idx = int(m.group(1)) - 1 if m else -1
        if 0 <= idx < len(state["given"]):
            r = state["given"][idx]
            jd = (JOBS.get(r.get("url")) or {}).get("jd") or ""
            return "第 %d 个：%s｜%s｜%s\n还缺：%s\n岗位摘要：%s" % (
                idx + 1, r["company"], r["title"], r.get("salary") or "面议",
                "、".join(r.get("missing") or []) or "无", jd[:80].replace("\n", " "))
        return "还没给到第 %d 个。" % (idx + 1)
    if tool == "pref":
        return "这是偏好或分类变更，我记下：%s。下次生效。" % text[:30]
    if tool == "count":
        n = len([r for r in ALL if r["gap"] < state["gap"] and sal_ok(r)])
        return "当前标准下符合条件的岗位共 %d 个。" % n

    if tool == "more":
        state["gap"] = round(state["gap"] + 0.1, 2)
        state["relaxed"] += 1
        rows = query()[:MAX_SHOW]
        if not rows:
            return "放宽到差距 %.2f 也没有新的了。这个方向已经给完。" % state["gap"]
        state["given"].extend(rows); save()
        print("放宽了一点，差距标准从 %.2f 到 %.2f。多出来这些：" % (state["gap"] - 0.1, state["gap"]))
        show(rows, widened=True)
        return "要更具体的哪个，说「第 N 个」。"

    # goal
    if state.get("pending") == "salary":
        m = re.search(r"(\d+)\s*[kK]", text)
        state["salary_min"] = int(m.group(1)) if m else None
        state["pending"] = None
    else:
        if not re.search(r"(\d+)\s*[kK]|薪资|工资|不限", text):
            state.update({"goal": text, "pending": "salary", "gap": BASE_GAP, "given": [], "relaxed": 0})
            save()
            return "先问一句：薪资下限大概多少？说「不限」也行。"
        m = re.search(r"(\d+)\s*[kK]", text)
        state.update({"goal": text, "gap": BASE_GAP, "given": [], "salary_min": int(m.group(1)) if m else None, "relaxed": 0})

    rows = query()[:MAX_SHOW]
    if not rows:
        save()
        return "按严格标准（差距 < %.2f）没有符合的。想放宽看看就说「放宽」。" % state["gap"]
    state["given"].extend(rows); save()
    print("找到 %d 个（差距标准 %.2f）：" % (len(rows), state["gap"]))
    show(rows)
    tail = "" if len(rows) >= 3 else " 也可以说「放宽」看差距大一点的。"
    return "要展开哪个说「第 N 个」。" + tail

def main():
    if "--demo" in sys.argv:
        for t in ["帮我找差距小的岗位", "25K", "第 1 个", "放宽", "现在一共有多少家", "这家公司值得去吗，帮我投一下"]:
            print("\n你：", t)
            print("助手：", ask(t))
        return
    print("可以直接说话。输入 exit 退出。")
    while True:
        try:
            text = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text in ("exit", "quit"):
            break
        if text:
            print("助手：", ask(text))

if __name__ == "__main__":
    main()
