#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多轮会话验收：5 组追问，检查改写后的问题是否带上文条件。"""
import sys

sys.path.insert(0, r"D:\Study\projects\jd-agent\scripts")
from session import Session

CASES = [
    (["深圳 做 Agent 的岗位", "那南山区的呢"], ["南山"]),
    (["深圳 Agent 岗位，20K 以上", "应届生能投吗"], ["应届", "深圳"]),
    (["深圳语音算法岗位", "第一个公司还招什么职位"], ["语音"]),
    (["推荐 RAG 岗位", "不要外包的"], ["RAG", "外包"]),
    (["广州 AI 岗位", "换成深圳"], ["深圳"]),
]

def main():
    ok = 0
    for i, (turns, must) in enumerate(CASES, 1):
        s = Session()
        s.add(turns[0], "回答占位")
        q = turns[0]
        for t in turns[1:]:
            q = s.rewrite(t)
            s.add(t, "回答占位")
        hit = all(w in q for w in must)
        ok += 1 if hit else 0
        print(("PASS" if hit else "FAIL"), i, "| 改写:", q, "| 需要:", must)
    print("RESULT", ok, "/", len(CASES))

if __name__ == "__main__":
    main()
