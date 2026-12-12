
# -*- coding: utf-8 -*-
import json, sys, io, os, re
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
ROOT = r"D:\Study\projects\jd-agent\data"

old = json.load(open(os.path.join(ROOT, "jd_clean.json"), encoding='utf-8'))
new = json.load(open(os.path.join(ROOT, "jd_new.json"), encoding='utf-8'))

def norm_old(r):
    return {
        "company": (r.get('company') or '').strip(),
        "title": (r.get('title') or '').strip(),
        "salary": (r.get('salary') or '').strip(),
        "exp": (r.get('exp') or '').strip(),
        "location": (r.get('addr') or '').strip(),
        "jd": (r.get('jd') or '').strip(),
        "url": (r.get('url') or '').strip(),
        "source": "oct2026",
        "keyword": "",
    }

def norm_new(r):
    tags = r.get('tags') or []
    return {
        "company": (r.get('company') or '').strip(),
        "title": (r.get('title') or '').strip(),
        "salary": "",
        "exp": " / ".join(tags),
        "location": (r.get('area') or '').strip(),
        "jd": (r.get('jd') or '').strip(),
        "url": (r.get('href') or '').strip(),
        "source": "nov2026",
        "keyword": r.get('keyword') or "",
    }

merged = {}
for r in old:
    x = norm_old(r)
    key = x['url'] or (x['company'] + '|' + x['title'])
    if key not in merged: merged[key] = x
for r in new:
    x = norm_new(r)
    key = x['url'] or (x['company'] + '|' + x['title'])
    if key not in merged: merged[key] = x

allr = list(merged.values())
print("旧:", len(old), "| 新:", len(new), "| 合并去重:", len(allr))
print("来源分布:", dict(Counter(r['source'] for r in allr)))
print("公司数:", len(set(r['company'] for r in allr if r['company'])))
lens = sorted(len(r['jd']) for r in allr)
print("JD 中位:", lens[len(lens)//2], "| P90:", lens[int(len(lens)*0.9)])

out = os.path.join(ROOT, "jd_all.json")
json.dump(allr, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print("输出:", out)

print("\n新数据关键词分布:")
for k, c in Counter(r['keyword'] for r in allr if r['keyword']).most_common():
    print(f"  {c:3d}  {k}")
