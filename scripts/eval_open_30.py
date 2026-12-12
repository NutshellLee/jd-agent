# -*- coding: utf-8 -*-
"""§十五.2 开放题评测：30 题跑 Agent -> 双判官 pass/fail -> 算一致率与 kappa"""
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from agent import run_agent
from llm_backend import generate, stats

qs = json.load(open(os.path.join(ROOT, "data", "open_eval_30.json"), encoding="utf-8"))["questions"]
print("题数:", len(qs), flush=True)

JUDGE = """你是评审。判断助手回答是否合格。

问题：%s

回答：%s

合格标准：直接回应了问题、给出了可核查的依据（数据或具体岗位/事实）、没有明显错误或回避。
只输出 JSON：{"pass": true 或 false, "why": "不超过 20 字"}
"""

def judge(prompt, model_):
    raw = ""
    try:
        raw = generate(prompt, temperature=0.0, no_thinking=True, model=model_)
    except Exception as e:
        return {"pass": None, "why": "ERR %s" % e}
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m: return {"pass": None, "why": (raw or "")[:40]}
    try:
        d = json.loads(m.group(0))
        return {"pass": bool(d.get("pass")), "why": str(d.get("why") or "")[:40]}
    except Exception:
        return {"pass": None, "why": (raw or "")[:40]}

out = []
t0 = time.time()
for i, item in enumerate(qs, 1):
    q = item["q"]
    try:
        ans, _ = run_agent(q, verbose=False)
    except Exception as e:
        ans = "AGENT_ERROR %s" % e
    j1 = judge(JUDGE % (q, (ans or "")[:1800]), "deepseek-flash")
    j2 = judge(JUDGE % (q, (ans or "")[:1800]), "deepseek-chat")
    rec = {"id": item["id"], "type": item["type"], "q": q, "answer": (ans or "")[:1200],
           "j1": j1, "j2": j2}
    out.append(rec)
    print("%2d %-4s j1=%s j2=%s | %s" % (i, item["type"], j1.get("pass"), j2.get("pass"), q[:26]), flush=True)

json.dump(out, open(os.path.join(ROOT, "data", "open_eval_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

pairs = [(r["j1"].get("pass"), r["j2"].get("pass")) for r in out if r["j1"].get("pass") is not None and r["j2"].get("pass") is not None]
n = len(pairs)
po = sum(1 for a, b in pairs if a == b) / n if n else 0
p1 = sum(1 for a, _ in pairs if a) / n if n else 0
p2 = sum(1 for _, b in pairs if b) / n if n else 0
pe = p1 * p2 + (1 - p1) * (1 - p2)
kappa = (po - pe) / (1 - pe) if pe < 1 else 0
by_type = {}
for r in out:
    if r["j1"].get("pass") is None or r["j2"].get("pass") is None: continue
    by_type.setdefault(r["type"], []).append((r["j1"]["pass"], r["j2"]["pass"]))
print("\n有效样本:", n)
print("判官一致率: %.3f | kappa: %.3f" % (po, kappa))
print("判官1 通过率: %.3f | 判官2 通过率: %.3f" % (p1, p2))
for t, v in by_type.items():
    both = sum(1 for a, b in v if a and b)
    print("  %s: %d 题, 双判官都通过 %d (%.2f)" % (t, len(v), both, both / len(v)))
print("调用统计:", stats(), "| 用时 %.1fs" % (time.time() - t0), flush=True)
