
# -*- coding: utf-8 -*-
import json, sys, io, os, re, glob
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = r"D:\Study\projects\jd-agent\data"
files = sorted(glob.glob(os.path.join(ROOT, "raw_batch*.json")))
recs = []
for f in files:
    try:
        d = json.load(open(f, encoding='utf-8'))
        recs.extend(d)
        print(f"{os.path.basename(f)}: {len(d)}")
    except Exception as e:
        print(f"{os.path.basename(f)}: ERR {e}")

seen = {}
for r in recs:
    h = r.get('href') or ''
    if not h: continue
    if h in seen: continue
    seen[h] = r
merged = list(seen.values())
print("\n合并去重后:", len(merged))

REQ = re.compile(r"岗位职责|工作职责|职位描述|任职要求|岗位要求|任职资格|职责描述|工作内容")
clean, bad = [], Counter()
for r in merged:
    jd = (r.get('jd') or '').strip()
    title = (r.get('title') or '').strip()
    if len(jd) < 80: bad['jd_too_short'] += 1; continue
    if not REQ.search(jd): bad['no_requirement'] += 1; continue
    if not (2 <= len(title) <= 40): bad['title_bad'] += 1; continue
    clean.append(r)
print("可用:", len(clean), "| 剔除:", dict(bad))

if clean:
    print("\n关键词分布:", dict(Counter(r['keyword'] for r in clean)))
    print("公司数:", len(set(r.get('company') for r in clean if r.get('company'))))
    lens = sorted(len(r['jd']) for r in clean)
    print("JD 长度 中位:", lens[len(lens)//2], "| 最短:", lens[0], "| 最长:", lens[-1])

out = os.path.join(ROOT, "jd_new.json")
json.dump(clean, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print("\n输出:", out)
