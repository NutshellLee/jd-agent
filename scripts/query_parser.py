#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查询条件抽取：从自然语言查询里抽出可结构化过滤的条件"""
import re, json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 区级词（南山/福田...）与城市级词分开处理：
# - 城市（深圳/广州/东莞/惠州）用于 area 字段硬过滤
# - "周边/附近" 把单城市扩成邻市集合
DISTRICTS = ["南山","福田","宝安","龙岗","龙华","罗湖","盐田","光明","坪山","大鹏","前海"]
CITIES = ["深圳", "广州", "东莞", "惠州"]
NEARBY = {
    "深圳": ["深圳", "广州", "东莞", "惠州"],
    "广州": ["广州", "佛山", "东莞", "深圳"],
    "东莞": ["东莞", "深圳", "广州", "惠州"],
    "惠州": ["惠州", "深圳", "东莞"],
}
NEGATIONS = ["不要求","不要","不想","不接受","排除","不去","不卡"]

def parse_query(q):
    """返回 {area, salary_min, salary_max, edu, exp, exclude, welfare, keyword}"""
    out = {"area": None, "salary_min": None, "salary_max": None,
           "edu": None, "exp": None, "exclude": [], "welfare": [], "keyword": q}
    # 区域：先城市，后区级；"周边/附近"标记扩展
    for c in CITIES:
        if c in q:
            out["area"] = c
            out["area_nearby"] = ("周边" in q or "附近" in q)
            break
    if not out.get("area"):
        for d in DISTRICTS:
            if d in q:
                out["area"] = d
                break
    # 薪资：50K以上 / 20K以下 / 15-30K
    m = re.search(r"(\d+)\s*[Kk]\s*以上", q)
    if m: out["salary_min"] = int(m.group(1))
    m = re.search(r"(\d+)\s*[Kk]\s*以下", q)
    if m: out["salary_max"] = int(m.group(1))
    m = re.search(r"(\d+)\s*[-到]\s*(\d+)\s*[Kk]", q)
    if m:
        out["salary_min"] = int(m.group(1)); out["salary_max"] = int(m.group(2))
    # 学历（注意否定前缀：不要求硕士 -> 排除硕士，不是过滤硕士）
    for e in ["博士","硕士","本科","大专","专科"]:
        idx = q.find(e)
        if idx < 0:
            continue
        prefix = q[max(0, idx-5):idx]
        if any(n in prefix for n in ["不要求","不要","不限","不卡","无"]):
            out["exclude"].append(e)
        else:
            out["edu"] = e
        break
    # 经验：区分"岗位要求 X 年以上"（required）和"用户 X 年经验"（match）
    m = re.search(r"(?:要求|需要|需)\s*(\d+)\s*年以上", q)
    if m:
        out["exp_min"] = int(m.group(1))
        out["exp_mode"] = "required"
    else:
        m = re.search(r"(\d+)\s*年\s*(以上|经验)", q)
        if m:
            out["exp_min"] = int(m.group(1))
            out["exp_mode"] = "match"
    # 福利
    for w in ["双休","不加班","五险一金","大小周","包吃","弹性"]:
        if w in q: out["welfare"].append(w)
    # 否定
    for n in NEGATIONS:
        idx = q.find(n)
        if idx >= 0:
            rest = q[idx+len(n):idx+len(n)+10]
            rest = re.split(r"[，,。；;、\s]", rest)[0]
            for suf in ["公司的岗位","公司","岗位","的"]:
                rest = rest.split(suf)[0]
            if 1 <= len(rest) <= 6:
                out["exclude"].append(rest)
    return out

if __name__ == "__main__":
    tests = [
        "双休 做多模态的岗位",
        "南山科技园的 AI 岗位",
        "50K 以上的 AI 岗位",
        "深圳 3 年经验 本科 做 Agent 的岗位",
        "不要外包公司的岗位",
        "20K 以上 不要求大厂背景的 RAG 岗位",
        "15-30K 的 RAG 岗位 本科",
    ]
    for q in tests:
        print(q, "->", json.dumps(parse_query(q), ensure_ascii=False))
