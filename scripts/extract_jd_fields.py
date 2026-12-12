#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""规则提取 JD 字段：词表正则扫描，秒级完成（不需要 LLM）"""
import json, os, sys, re, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
from config import ROOT

SRC = os.path.join(ROOT, "data", "jd_final_new.json")
OUT = os.path.join(ROOT, "data", "jd_fields.json")

WELFARE = ["双休", "五险一金", "六险一金", "弹性工作", "弹性", "期权", "股票", "包吃", "包住", "包吃住",
           "年终奖", "13薪", "14薪", "15薪", "16薪", "带薪年假", "补充医疗", "免费班车", "三餐", "下午茶",
           "大小周", "不加班", "加班补贴", "住房补贴", "交通补贴", "定期体检", "团建", "旅游"]
SOFT = ["产品思维", "沟通能力", "沟通", "英语", "英文", "带团队", "团队管理", "抗压", "主动", "学习能力",
        "逻辑思维", "文档能力", "跨部门", "协调", "责任心", "owner", "Ownership", "自驱", "数据分析"]
COMPANY_TYPE = ["大厂", "巨头", "上市公司", "国企", "央企", "外企", "创业公司", "初创", "独角兽", "小团队",
                "工作室", "集团", "银行", "保险", "证券", "政府", "事业单位", "高校"]

def extract(j):
    txt = ((j.get("jd") or "") + " " + (j.get("title") or "") + " " + (j.get("company") or ""))
    out = {"welfare": [], "soft": [], "company_type": []}
    for w in WELFARE:
        if w in txt:
            out["welfare"].append(w)
    for s in SOFT:
        if s.lower() in txt.lower():
            out["soft"].append(s)
    for c in COMPANY_TYPE:
        if c in txt:
            out["company_type"].append(c)
    return out

jobs = json.load(open(SRC, encoding="utf-8"))
t0 = time.time()
results = {}
for j in jobs:
    results[j.get("url")] = extract(j)
json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

from collections import Counter
cw = Counter()
for v in results.values():
    for w in v["welfare"]: cw[w] += 1
print(f"完成 {len(results)} 条，耗时 {time.time()-t0:.2f}s")
print("福利覆盖 top:", cw.most_common(12))
nw = sum(1 for v in results.values() if v["welfare"])
print(f"有福利关键词的: {nw}/{len(results)}")
