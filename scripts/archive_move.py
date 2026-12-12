# -*- coding: utf-8 -*-
import os, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Study\projects\jd-agent\scripts"
ARC = os.path.join(ROOT, "archive")
os.makedirs(ARC, exist_ok=True)
files = ["planner_demo.py", "planner_demo2.py", "planner_demo3.py", "gap_v2.py", "gap_v3.py",
         "agent_multi.py", "bench_qdrant.py", "teach_race.py", "recommend_reflect.py",
         "recommend_reflect2.py", "reason_recommend.py", "decision_experiment.py",
         "min_gap_task.py", "agent_langgraph.py", "strict_search.py",
         "probe_one.py", "probe_hard.py", "probe_security.py", "probe_count.py", "probe_count2.py",
         "probe_regress.py", "probe_audit.py", "eval_quick.py", "gate_rerank.py", "calibrate_rank.py",
         "ai_label_match.py", "build_match_eval.py", "extract_jd_pilot.py"]
moved = 0
for f in files:
    src = os.path.join(ROOT, f)
    dst = os.path.join(ARC, f)
    if os.path.exists(src) and not os.path.exists(dst):
        shutil.move(src, dst)
        moved += 1
print("归档 %d 个文件到 scripts/archive/" % moved)
print("archive 现有:", len(os.listdir(ARC)))
