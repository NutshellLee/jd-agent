# -*- coding: utf-8 -*-
"""任务：找与简历差距最小的岗位。
固定流程（计划可见）：约束解析 -> 候选 -> 逐岗差距 -> 排序 -> 自检 -> 输出
"""
import json, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, ROOT + r"\scripts")
import agent as A

resume = open(ROOT + r"\data\resume_text.txt", encoding="utf-8").read()
ms = json.load(open(ROOT + r"\data\match_set.json", encoding="utf-8"))
jobs = ms["jobs"]

# 步骤 1：约束解析
years = ms.get("years") or 3.5
print("== 步骤1 约束 ==")
print("  年限:", years, "| 技能数:", len(ms.get("resume_skills") or []))
print("  城市: 深圳 | 薪资下限: 20K | 方向: 不限（按差距排）")

# 步骤 2：候选（match_set 已做过经验硬筛）
print("\n== 步骤2 候选 ==  %d 个" % len(jobs))

# 步骤 3：逐岗差距
def sal_low(s):
    m = re.match(r"(\d+)-(\d+)K", s or "")
    return int(m.group(1)) if m else None

rows = []
for j in jobs:
    gap = (1 - j["cov"]) * 1.0
    reasons = []
    if j.get("exp") and "不限" not in j["exp"]:
        m = re.match(r"(\d+)\s*[-到]\s*(\d+)\s*年", j["exp"])
        if m and not (int(m.group(1)) <= years + 1 and years <= int(m.group(2))):
            gap += 0.15; reasons.append("经验档不匹配")
    area = str(j.get("area") or "")
    if "深圳" not in area and area:
        gap += 0.10; reasons.append("非深圳")
    sl = sal_low(j.get("salary"))
    if sl is not None and sl < 20:
        gap += 0.10; reasons.append("薪资下限低于 20K")
    if any(w in (j.get("title") or "") for w in ("研究", "科学家", "专家")):
        gap += 0.10; reasons.append("偏研究/专家级")
    rows.append({**j, "gap": round(gap, 3), "penalty_reasons": reasons})
rows.sort(key=lambda x: x["gap"])

# 步骤 4：自检（差距最小的必须硬条件全过）
passed = [r for r in rows if not r["penalty_reasons"]]
print("\n== 步骤3/4 差距排序 + 自检 ==")
print("  无惩罚项（硬条件全过）:", len(passed), "个")

# 步骤 5：输出前 5
print("\n== 与你差距最小的 5 个岗位 ==")
for i, r in enumerate(passed[:5], 1):
    print("\n%d. %s | %s | %s | %s | %s" % (i, r.get("company"), r.get("title"), r.get("salary"), r.get("exp"), r.get("area")))
    print("   差距分: %.3f（越小越近） | 技能覆盖: %.2f" % (r["gap"], r["cov"]))
    print("   已具备:", "、".join(r.get("matched") or []) or "无")
    print("   还缺:", "、".join(r.get("missing") or []) or "无")
