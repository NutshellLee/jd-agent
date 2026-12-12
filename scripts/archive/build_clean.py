
# -*- coding: utf-8 -*-
import json, sys, io, re, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
ROOT = r"D:\Study\projects\jd-agent"
data = json.load(open(r"D:\Study\_boss_data\merged.json", encoding='utf-8'))
docs = json.load(open(os.path.join(ROOT, "index", "jd_docs.json"), encoding='utf-8'))

REQ = re.compile(r"岗位职责|工作职责|职位描述|任职要求|岗位要求|任职资格|职责描述|工作内容|岗位说明")
BAD_TITLE = re.compile(r"^[0-9一二三四五六七八九十]+[、.．）)]|：$|。$|^·|^\*|^【")

def title_ok(t):
    t = (t or '').strip()
    if not (2 <= len(t) <= 28): return False
    if any(c in t for c in "。；：\n,，"): return False
    if BAD_TITLE.search(t): return False
    if re.search(r"环境|福利|待遇|休假|奖励|补贴|地址|邮箱|联系", t): return False
    return True

clean = []
for i, d in enumerate(data):
    t = (d.get('jobTitle') or '').strip()
    jd = d.get('jd') or ''
    if title_ok(t) and REQ.search(jd):
        clean.append(i)

json.dump(clean, open(os.path.join(ROOT, "index", "clean_ids.json"), "w"), ensure_ascii=False)
print("可用条数:", len(clean), "/", len(data))
print("\n可用集里的薪资分布抽样:")
import re as _re
def sal_low(s):
    m = _re.match(r"(\d+)", s or "")
    return int(m.group(1)) if m else None
vals = [sal_low(data[i].get('salary')) for i in clean]
vals = [v for v in vals if v]
print("有效薪资条数:", len(vals), "| 有薪资:", len(vals), "| 无/非月薪:", len(clean)-len(vals))
if vals: print("月薪下限 中位:", sorted(vals)[len(vals)//2], "K")

titles = {}
for i in clean:
    t = data[i].get('jobTitle')
    titles[t] = titles.get(t, 0) + 1
print("\n可用集岗位标题 top8:")
for t, c in sorted(titles.items(), key=lambda x: -x[1])[:8]:
    print(f"  {c}  {t}")
