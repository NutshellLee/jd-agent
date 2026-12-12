import json, re, os, statistics
from config import ROOT
data = json.load(open(os.path.join(ROOT, "data", "jd_final_new.json"), encoding="utf-8"))
pat = re.compile(r'(?<=[\u4e00-\u9fff])\n(?=[\u4e00-\u9fff])')
prev_lens, next_lens = [], []
for j in data:
    t = j.get("jd") or ""
    for m in pat.finditer(t):
        p = m.start()
        line_start = t.rfind("\n", 0, p) + 1
        prev = t[line_start:p]
        n = m.end()
        line_end = t.find("\n", n)
        nxt = t[n:line_end if line_end != -1 else len(t)]
        prev_lens.append(len(prev))
        next_lens.append(len(nxt))
print("断字处上一行长度: min", min(prev_lens), "中位", statistics.median(prev_lens), "p90", sorted(prev_lens)[int(len(prev_lens)*0.9)], "max", max(prev_lens))
print("断字处下一行长度: 中位", statistics.median(next_lens), "p90", sorted(next_lens)[int(len(next_lens)*0.9)])
# 上一行短(<8) 的比例
short = sum(1 for l in prev_lens if l < 8)
print(f"上一行长度<8 的断字处: {short}/{len(prev_lens)} ({short/len(prev_lens)*100:.1f}%)")
