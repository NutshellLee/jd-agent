#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""会话状态：多轮上下文改写与历史窗口。

用法：
  s = Session()
  q2 = s.rewrite("那南山区的呢")   # 结合上一轮改写成可独立检索的问题
  ans, trace = run_agent(q2, resume, s.history())
  s.add("那南山区的呢", ans, trace)
"""
import os
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0]) if "\\" in __file__ else None

from llm_backend import generate


class Session:
    def __init__(self, max_turns=None):
        self.turns = []
        if max_turns is None:
            try:
                max_turns = int(os.environ.get("JD_SESSION_TURNS") or 8)
            except ValueError:
                max_turns = 8
        self.max_turns = max(1, max_turns)

    def history(self):
        """给 run_agent 的历史窗口，最多 max_turns 轮。"""
        return [(t["q"], t["a"]) for t in self.turns][-self.max_turns:]

    def add(self, q, a, trace=None):
        self.turns.append({"q": q, "a": a or "", "trace": trace or []})
        self.turns = self.turns[-self.max_turns:]

    def rewrite(self, question):
        """把追问改写成独立问题；无历史时原样返回。"""
        if not self.turns:
            return question
        hist = "\n".join(
            "用户：%s\n助手：%s" % (t["q"], (t["a"] or "")[:120]) for t in self.turns[-3:]
        )
        prompt = (
            "把最后一句话改写成可以独立检索的完整问题。规则：保留上文已有的条件（城市、薪资、技能等），"
            "把指代（那、这、它、刚才、换成）替换成具体内容。只输出改写后的问题，不要解释。\n"
            "对话：\n" + hist + "\n用户：" + question + "\n改写："
        )
        try:
            out = generate(prompt, temperature=0.1, no_thinking=True)
            out = (out or "").strip().splitlines()[0].strip().strip("。")
            if out and out != question and len(out) <= 120:
                return out
        except Exception:
            pass
        return self._fallback(question)

    def _fallback(self, question):
        last = self.turns[-1]["q"]
        follow = any(w in question for w in ("那", "这", "它", "换", "还", "呢", "刚才", "其他", "不要", "不要求"))
        if follow or question.endswith(("吗", "呢", "?", "？")) or len(question) <= 10:
            return (last + " " + question).strip()
        return question
