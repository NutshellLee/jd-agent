
# -*- coding: utf-8 -*-
import json, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
ROOT = r"D:\Study\projects\jd-agent\data"

data = json.load(open(os.path.join(ROOT, "jd_final.json"), encoding='utf-8'))
sal = json.load(open(os.path.join(ROOT, "salary_detail.json"), encoding='utf-8'))

filled = 0
for d in data:
    rec = sal.get(d.get('url') or '')
    if rec and rec.get('salary'):
        d['salary'] = rec['salary']
        filled += 1
    else:
        d['salary'] = ''

json.dump(data, open(os.path.join(ROOT, "jd_final.json"), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

total = len(data)
print(f"总条数: {total}")
print(f"有薪资: {filled}  覆盖率: {filled/total*100:.1f}%")
print(f"无薪资: {total-filled}")

# 统计薪资分布
import re
lows = []
for d in data:
    m = re.match(r"(\d+)-(\d+)K", d.get('salary') or '')
    if m: lows.append(int(m.group(1)))
lows.sort()
if lows:
    print(f"\n薪资下限(有数据的 {len(lows)} 条): 最小 {lows[0]}K, 中位 {lows[len(lows)//2]}K, 最大 {lows[-1]}K")
