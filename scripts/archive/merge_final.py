
# -*- coding: utf-8 -*-
import json, sys, io, os
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
ROOT = r"D:\Study\projects\jd-agent\data"

def load(name):
    p = os.path.join(ROOT, name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else []

old = load("jd_clean.json")       # 10月 273
new1 = load("jd_new.json")        # 11月首轮 162
new2 = load("jd_expand.json")     # 11月扩量 452

def norm_old(r):
    return {"company": (r.get('company') or '').strip(), "title": (r.get('title') or '').strip(),
            "keyword": "", "area": (r.get('addr') or '').strip(), "tags": [],
            "addr": (r.get('addr') or '').strip(), "jd": (r.get('jd') or '').strip(),
            "url": (r.get('url') or '').strip(), "source": "oct2026"}

def norm_n1(r):
    tags = r.get('tags') or []
    return {"company": (r.get('company') or '').strip(), "title": (r.get('title') or '').strip(),
            "keyword": r.get('keyword') or "", "area": (r.get('area') or '').strip(), "tags": tags if isinstance(tags, list) else [],
            "addr": (r.get('addr') or '').strip(), "jd": (r.get('jd') or '').strip(),
            "url": (r.get('href') or r.get('url') or '').strip(), "source": "nov2026a"}

merged = {}
for r in old:
    x = norm_old(r); k = x['url'] or (x['company'] + '|' + x['title'])
    if k not in merged: merged[k] = x
for r in new1:
    x = norm_n1(r); k = x['url'] or (x['company'] + '|' + x['title'])
    if k not in merged: merged[k] = x
for r in new2:
    k = r['url'] or (r['company'] + '|' + r['title'])
    if k not in merged: merged[k] = r

allr = list(merged.values())
out = os.path.join(ROOT, "jd_final.json")
json.dump(allr, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print("旧:", len(old), "| 首轮:", len(new1), "| 扩量:", len(new2))
print("合并去重:", len(allr))
print("来源:", dict(Counter(x['source'] for x in allr)))
print("公司数:", len(set(x['company'] for x in allr if x['company'])))
lens = sorted(len(x['jd']) for x in allr)
print("JD 中位:", lens[len(lens)//2], "| P90:", lens[int(len(lens)*0.9)], "| 最长:", lens[-1])
print("总字数(万):", round(sum(lens)/10000, 1))
print("输出:", out)
