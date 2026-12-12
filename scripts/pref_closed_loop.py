#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""偏好更新三段式闭环验收"""
import json, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent"
PY = sys.executable
PREFS = os.path.join(ROOT, "data", "prefs.json")
LAST = os.path.join(ROOT, "data", "agent_loop_last.json")

def reset():
    p = json.load(open(PREFS, encoding="utf-8"))
    p["exclude_directions"] = []
    json.dump(p, open(PREFS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def run_loop():
    env = dict(os.environ, GOAL_GAP="0.9", GOAL_TARGET="5", PYTHONIOENCODING="utf-8")
    subprocess.run([PY, os.path.join(ROOT, "scripts", "agent_loop.py")], cwd=ROOT, env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return json.load(open(LAST, encoding="utf-8"))

def upd(text):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([PY, os.path.join(ROOT, "scripts", "prefs_update.py"), text], cwd=ROOT,
                       env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "").strip()

def count_cat(rows, cat="视觉"):
    return sum(1 for r in rows if r.get("domain") == cat)

result = []
reset()
rows = run_loop()
base = count_cat(rows)
result.append(("基线（未排除）", "视觉出现 %d 条" % base, base > 0))

msg = upd("视觉算法岗不考虑")
rows = run_loop()
after = count_cat(rows)
result.append(("说「不要视觉」", msg + " | 视觉出现 %d 条" % after, after == 0))

msg = upd("视觉可以看看")
rows = run_loop()
back = count_cat(rows)
result.append(("说「视觉可以看看」", msg + " | 视觉出现 %d 条" % back, back > 0))

print("\n三段式闭环：")
ok = True
for name, detail, passed in result:
    print("  [%s] %s — %s" % ("PASS" if passed else "FAIL", name, detail))
    ok = ok and passed
print("\n总体：", "PASS" if ok else "FAIL")
reset()
print("已重置 prefs.exclude_directions")
