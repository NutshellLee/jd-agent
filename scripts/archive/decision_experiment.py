# -*- coding: utf-8 -*-
"""自主决策实验：同一状态下，写死规则 vs 模型选择动作空间"""
import json, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from llm_backend import generate

ACTIONS = {
 "loosen_gap": "放宽差距阈值（当前阈值 +0.1）",
 "lower_salary": "降低薪资下限（-5K）",
 "expand_domain": "扩大方向范围（加入语音/视觉）",
 "relax_city": "放宽城市限制",
 "stop": "停止并如实报告当前结果",
}

STATES = [
 {"passed": 1, "target": 5, "gap_th": 0.60, "salary": 25, "city": "深圳", "round": 1, "note": "达标1个，差距0.512和0.55就卡在阈值边缘"},
 {"passed": 3, "target": 5, "gap_th": 0.60, "salary": 25, "city": "深圳", "round": 1, "note": "达标3个，阈值边缘有2个0.61和0.62"},
 {"passed": 0, "target": 5, "gap_th": 0.35, "salary": 30, "city": "深圳", "round": 2, "note": "连续两轮0个，薪资30K偏高"},
 {"passed": 4, "target": 5, "gap_th": 0.70, "salary": 25, "city": "深圳", "round": 2, "note": "只差1个，阈值外最近的是0.72"},
 {"passed": 2, "target": 5, "gap_th": 0.55, "salary": 20, "city": "深圳", "round": 3, "note": "第3轮，薪资已是最低，达标2个"},
]

def rule_choice(s):
    if s["passed"] >= s["target"]:
        return "stop", "已达标"
    if s["salary"] > 20 and s["passed"] <= 1:
        return "lower_salary", "达标不足且薪资仍高于下限"
    if s["gap_th"] < 0.8:
        return "loosen_gap", "按轮次放宽阈值"
    return "stop", "条件已到极限"

PROMPT = """你是求职 Agent 的决策器。目标：找 %d 个差距达标的岗位。

当前状态：
- 第 %d 轮
- 达标 %d 个
- 差距阈值 %.2f
- 薪资下限 %dK
- 城市 %s
- 观察：%s

可选动作（只能选一个）：
%s

只输出 JSON：{"action": "动作名", "reason": "不超过 30 字，说明为什么这个动作最有效"}
"""

print("状态 | 写死规则 | 模型 | 推荐对比")
for i, s in enumerate(STATES, 1):
    act_rule, why_rule = rule_choice(s)
    raw = generate(PROMPT % (s["target"], s["round"], s["passed"], s["gap_th"], s["salary"], s["city"],
                             s["note"], "\n".join("- %s: %s" % (k, v) for k, v in ACTIONS.items())),
                   temperature=0.0, no_thinking=True)
    m = re.search(r"\{.*\}", raw or "", re.S)
    a = {}
    if m:
        try: a = json.loads(m.group(0))
        except Exception: pass
    print("\n%d. 达标 %d/%d 阈值%.2f 薪资%dk" % (i, s["passed"], s["target"], s["gap_th"], s["salary"]))
    print("   规则: %-12s %s" % (act_rule, why_rule))
    print("   模型: %-12s %s" % (a.get("action"), a.get("reason")))
    print("   一致:", "是" if a.get("action") == act_rule else "否")
