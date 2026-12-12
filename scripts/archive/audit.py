
# -*- coding: utf-8 -*-
import json, sys, io, re
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
data = json.load(open(r"D:\Study\_boss_data\merged.json", encoding='utf-8'))

REQ = re.compile(r"岗位职责|工作职责|职位描述|任职要求|岗位要求|任职资格|职责描述|工作内容|你将|岗位说明|我们希望")
BAD_TITLE = re.compile(r"^[0-9一二三四五六七八九十]+[、.．）)]|：$|。$|^·|^\*|^【")

def title_ok(t):
    t = (t or '').strip()
    if not (2 <= len(t) <= 28): return False
    if any(c in t for c in "。；：\n,，"): return False
    if BAD_TITLE.search(t): return False
    if re.search(r"环境|福利|待遇|休假|奖励|补贴|地址|邮箱|联系", t): return False
    return True

stats = Counter()
rows = []
for d in data:
    t = (d.get('jobTitle') or '').strip()
    jd = (d.get('jd') or '')
    ok_title = title_ok(t)
    has_req = bool(REQ.search(jd))
    stats['ok_title' if ok_title else 'bad_title'] += 1
    stats['has_req' if has_req else 'no_req'] += 1
    if ok_title and has_req: stats['usable'] += 1
    rows.append((d.get('name'), t, ok_title, has_req, len(jd), jd[:50].replace('\n',' ')))

print("总条数:", len(data))
print("标题正常:", stats['ok_title'], "| 标题异常:", stats['bad_title'])
print("正文含职责/要求字样:", stats['has_req'], "| 不含:", stats['no_req'])
print("两项都合格:", stats['usable'])

print("\n=== 标题异常且正文无职责的样例 ===")
n = 0
for name, t, ok, hr, ln, snip in rows:
    if not ok and not hr and n < 6:
        print(f"- {name} | 标题[{t[:24]}] | 正文[{snip}]")
        n += 1
