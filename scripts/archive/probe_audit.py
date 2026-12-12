# -*- coding: utf-8 -*-
import sys, json
sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from server import mask
samples = [
 "联系我 13812345678 或 zhang.san@example.com",
 "身份证 440301199001011234 请勿外传",
 "银行卡 6222021234567890123",
 "岗位薪资 20-40K，要求 3-5 年", 
]
print("== 脱敏测试 ==")
for s in samples:
    print(" 原:", s)
    print(" 后:", mask(s))
print("\n== 审计日志 ==")
try:
    lines = open(r"D:\Study\projects\jd-agent\reports\audit.jsonl", encoding="utf-8").read().strip().split("\n")
    for l in lines[-6:]:
        print(" ", l)
except Exception as e:
    print(" 无审计文件:", e)
