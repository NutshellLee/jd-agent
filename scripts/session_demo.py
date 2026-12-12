#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""会话级 Agent 演示：工具路由 + 澄清 + 失败恢复 + 跨会话状态。"""
import json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
STATE_FILE = os.path.join(ROOT, "data", "session_state.json")
cache = json.load(open(os.path.join(ROOT, "data", "jd_struct_cache.json"), encoding="utf-8"))
ms = json.load(open(os.path.join(ROOT, "data", "match_set.json"), encoding="utf-8"))
JOBS = {j.get("url"): j for j in json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))}
facts = (cache.get("resume") or {}).get("facts") or []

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
        req = st["skills"][:8]
        gap = 1 - sum(lv(s) for s in req) / len(req)
        rows.append({"company": c.get("company"), "title": c.get("title"), "salary": c.get("salary"),
                     "exp": c.get("exp"), "url": c.get("url"), "gap": round(gap, 3),
                     "missing": [s for s in req if lv(s) == 0]})
    rows.sort(key=lambda x: x["gap"])
    return rows

ALL = build()
state = {"goal": "", "threshold": 0.6, "given": [], "round": 0, "active": False,
         "pending": None, "salary_min": 0}
if os.path.exists(STATE_FILE) and "--fresh" not in sys.argv:
    try:
        s = json.load(open(STATE_FILE, encoding="utf-8"))
        state.update({"goal": s.get("goal", ""), "threshold": s.get("threshold", 0.6),
                      "given": s.get("given", []), "round": s.get("round", 0), "active": True,
                      "salary_min": s.get("salary_min", 0)})
        print("已恢复会话：已给 %d 个岗位，阈值 %.2f" % (len(state["given"]), state["threshold"]))
    except Exception:
        pass
print("会话开始 | 候选岗位 %d 个" % len(ALL))

def choose_tool(utt):
    if any(w in utt for w in ("投递", "帮我投", "投一下", "投简历", "面试", "谈薪", "offer", "内推",
                               "背调", "公司怎么样", "值得去", "裁员", "要不要去")):
        return "boundary"
    if re.search(r"第\s*\d+\s*个|展开", utt):
        return "detail"
    if any(w in utt for w in ("再来", "还有", "继续", "别的", "更多")):
        return "more"
    if any(w in utt for w in ("几家", "多少个", "多少家", "几个", "数量", "统计", "一共")):
        return "count"
    if any(w in utt for w in ("不要", "不考虑", "排除", "可以看", "加回来", "应该算", "不算")):
        return "pref"
    return "goal_search"

def sal_ok(r, lo):
    if not lo:
        return True
    m = re.match(r"(\d+)-", str(r.get("salary") or ""))
    return bool(m) and int(m.group(1)) >= lo

def save():
    json.dump({"goal": state["goal"], "threshold": state["threshold"],
               "given": [{"url": g.get("url"), "company": g.get("company"), "title": g.get("title")} for g in state["given"]],
               "round": state["round"], "salary_min": state.get("salary_min", 0)},
              open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def fresh_rows():
    lo = state.get("salary_min") or 0
    have = {g.get("url") for g in state["given"]}
    return [r for r in ALL if r["gap"] < state["threshold"] and sal_ok(r, lo) and r.get("url") not in have]

def turn(utt):
    state["round"] += 1
    tool = choose_tool(utt)
    print("\n用户:", utt)
    print("  [路由] %s" % tool)

    if tool == "detail":
        m = re.search(r"第\s*(\d+)\s*个", utt)
        idx = int(m.group(1)) - 1 if m else -1
        if 0 <= idx < len(state["given"]):
            r = state["given"][idx]
            print("助手: 第 %d 个是 %s｜%s｜%s" % (idx + 1, r["company"], r["title"], r["salary"]))
            print("      还缺:", "、".join(r.get("missing") or []) or "无")
            jd = (JOBS.get(r.get("url")) or {}).get("jd") or ""
            print("      JD 摘要:", jd[:100].replace("\n", " "))
        else:
            print("助手: 还没给到第 %d 个。" % (idx + 1))
        return

    if tool == "boundary":
        print("助手（边界）: 这类不属于我能做的范围——投递跟进、面试、谈薪、公司内情我都不处理。")
        print("      我只负责：按简历找岗位、算差距、给推荐和理由。")
        return

    if tool == "pref":
        print("助手: 这是偏好/定义变更，交给 prefs_update.py 或 filters_proposal.py 处理。")
        return

    if tool == "more":
        if not state["active"]:
            print("助手: 之前没有进行中的任务，先说目标吧。")
            return
        state["threshold"] = round(state["threshold"] + 0.1, 2)
        print("助手: 接着上一轮（%s），阈值放宽到 %.2f。" % (state["goal"], state["threshold"]))

    elif tool == "count":
        lo = state.get("salary_min") or 0
        n = len([r for r in ALL if r["gap"] < state["threshold"] and sal_ok(r, lo)])
        print("助手: 当前阈值 %.2f、薪资下限 %sK 下，候选共 %d 个。" % (state["threshold"], lo or "不限", n))
        return

    else:  # goal_search
        if state.get("pending") == "salary":
            m = re.search(r"(\d+)\s*[kK]", utt)
            state["salary_min"] = int(m.group(1)) if m else 0
            state["pending"] = None
            print("助手: 记下薪资下限 %sK，继续原任务（%s）。" % (state["salary_min"] or "不限", state["goal"]))
        else:
            if not re.search(r"(\d+)\s*[kK]|薪资|工资|不限", utt):
                state["pending"] = "salary"
                state["goal"] = utt
                state["active"] = True
                print("助手（澄清）: 先确认薪资下限，比如 25K；回「不限」表示不设下限。")
                save()
                return
            state.update({"goal": utt, "threshold": 0.6, "given": [], "active": True})
            print("助手: 新任务（%s），阈值 %.2f。" % (utt, state["threshold"]))

    rows = fresh_rows()
    if not rows:
        for _ in range(3):
            state["threshold"] = round(state["threshold"] + 0.1, 2)
            rows = fresh_rows()
            if rows:
                print("助手（失败恢复）: 阈值放宽到 %.2f 后找到新岗位。" % state["threshold"])
                break
    take = rows[:3]
    if not take:
        print("助手（边界）: 放宽到 %.2f 仍没有新岗位，这个方向已给完。" % state["threshold"])
        save()
        return
    for i, r in enumerate(take, 1):
        print("  %d. %.3f | %s | %s | %s" % (i, r["gap"], r["company"], r["title"], r["salary"]))
    state["given"].extend(take)
    print("  （已累计给出 %d 个，不重复）" % len(state["given"]))
    save()

turn("帮我找差距小的岗位")
turn("25K")
turn("再来几个")
turn("第 2 个展开")
turn("现在一共有多少家")
turn("视觉算法岗不考虑")
turn("这家公司值得去吗，帮我投一下")
print("\n已保存会话：%d 个已给岗位" % len(state["given"]))
