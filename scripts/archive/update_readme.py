# -*- coding: utf-8 -*-
# 按数据文件重算 README 里的数据表。用法：python scripts/update_readme.py [json路径]
import json, os, re, sys

ROOT = r"D:\Study\projects\jd-agent"
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "jd_final_new.json")
data = json.load(open(src, encoding="utf-8"))

def base_k(s):
    m = re.match(r"(\d+)(?:-(\d+))?K", str(s or ""))
    return int(m.group(1)) if m else None

n = len(data)
companies = len({(d.get("company") or "").strip() for d in data if (d.get("company") or "").strip()})
chars = sum(len(d.get("jd") or "") for d in data)
sal = [base_k(d.get("salary")) for d in data]
sal = [x for x in sal if x is not None]
med = sorted(sal)[len(sal) // 2] if sal else 0

readme = os.path.join(ROOT, "README.md")
t = open(readme, encoding="utf-8").read()
t = re.sub(r"用 \d+ 条深圳", f"用 {n} 条深圳", t, count=1)
t = re.sub(r"\| 岗位数 \| \d+ \|", f"| 岗位数 | {n} |", t, count=1)
t = re.sub(r"\| 公司数 \| \d+ \|", f"| 公司数 | {companies} |", t, count=1)
t = re.sub(r"\| JD 总字数 \| [\d.]+ 万字 \|", f"| JD 总字数 | {chars/10000:.1f} 万字 |", t, count=1)
t = re.sub(r"\| 有薪资的条数 \| \d+（[\d.]+%）\s*\|", f"| 有薪资的条数 | {len(sal)}（{len(sal)/n*100:.1f}%）|", t, count=1)
t = re.sub(r"\| 薪资下限中位 \| \d+K \|", f"| 薪资下限中位 | {med}K |", t, count=1)
open(readme, "w", encoding="utf-8").write(t)
print(f"岗位 {n}，公司 {companies}，总字数 {chars}，有薪资 {len(sal)}，下限中位 {med}K")
