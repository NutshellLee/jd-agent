
# -*- coding: utf-8 -*-
import json, sys, io, re, os
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

SRC = r"D:\Study\_boss_data\merged.json"
OUT = r"D:\Study\projects\jd-agent\data\jd_clean.json"
data = json.load(open(SRC, encoding='utf-8'))

REQ = re.compile(r"岗位职责|工作职责|职位描述|任职要求|岗位要求|任职资格|职责描述|工作内容|岗位说明")
BAD_TITLE = re.compile(r"^[0-9一二三四五六七八九十]+[、.．）)]|：$|。$|^·|^\*|^【")

def title_ok(t):
    t = (t or '').strip()
    if not (2 <= len(t) <= 28): return False
    if any(c in t for c in "。；：\n,，"): return False
    if BAD_TITLE.search(t): return False
    if re.search(r"环境|福利|待遇|休假|奖励|补贴|地址|邮箱|联系", t): return False
    return True

def norm_text(s):
    s = (s or "").replace("\r", "\n")
    s = re.sub(r"[\uE000-\uF8FF]", "", s)      # 私有区乱码（BOSS 加密字符）
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()

clean, dropped = [], []
seen = set()
for d in data:
    name = (d.get('name') or '').strip()
    title = (d.get('jobTitle') or '').strip()
    jd = norm_text(d.get('jd'))
    intro = norm_text(d.get('intro'))
    reason = None
    if not title_ok(title): reason = "title_bad"
    elif not REQ.search(jd): reason = "no_requirement_section"
    elif len(jd) < 80: reason = "jd_too_short"
    key = (name, title)
    if not reason and key in seen: reason = "duplicate"
    if reason:
        dropped.append({"name": name, "title": title, "reason": reason})
        continue
    seen.add(key)
    clean.append({
        "company": name,
        "title": title,
        "salary": d.get('salary'),
        "exp": d.get('exp'),
        "addr": d.get('addr'),
        "jd": jd,
        "intro": intro,
        "url": d.get('jobUrl'),
        "char_count": len(jd),
    })

json.dump(clean, open(OUT, "w", encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(dropped, open(r"D:\Study\projects\jd-agent\data\jd_dropped.json", "w", encoding='utf-8'), ensure_ascii=False, indent=1)

print("原始:", len(data))
print("保留:", len(clean))
print("剔除:", len(dropped))
print("\n剔除原因分布:")
for r, c in Counter(x["reason"] for x in dropped).most_common():
    print(f"  {r:24s} {c}")
print("\n保留集正文长度: 最短", min(x['char_count'] for x in clean), "| 中位",
      sorted(x['char_count'] for x in clean)[len(clean)//2], "| 最长", max(x['char_count'] for x in clean))
print("保留集公司去重:", len(set(x['company'] for x in clean)))
print("\n输出:", OUT)
