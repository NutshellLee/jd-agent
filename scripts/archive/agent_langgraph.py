#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LangGraph 版 Agent：图编排（plan → act → plan）替代 while 循环，复用 agent.py 工具"""
import json, os, sys, time, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from typing import TypedDict

from langgraph.graph import StateGraph, END
from llm_backend import generate
import agent as A

MAX_STEPS = 5

class AgentState(TypedDict):
    question: str
    resume: str
    history: list
    trace: list
    step: int
    done: bool
    answer: str

def _extract_json(s):
    m = re.search(r"\{.*\}", s, re.S)
    if m:
        try: return json.loads(m.group(0))
        except: pass
    m2 = re.search(r'"answer"\s*:\s*"(.*)', s, re.S)
    if m2:
        return {"action": "final", "answer": m2.group(1).rstrip().rstrip('"')}
    return None

def plan_node(state: AgentState):
    hist = ""
    for t in state["trace"]:
        hist += f"\n{t['step']}. {t.get('action')} {json.dumps(t.get('args',{}),ensure_ascii=False)} -> {str(t.get('result'))[:150]}"
    plan_sys = A.PLAN_SYS.format(TOOLS=json.dumps(A.TOOLS, ensure_ascii=False))
    prompt = (plan_sys + "\n\n问题：" + state["question"]
              + "\n简历：" + (state["resume"][:300] if state["resume"] else "无")
              + "\n历史：" + hist + "\n\n输出 JSON。")
    raw = generate(prompt, temperature=0.2)
    obj = _extract_json(raw) or {"action": "final", "answer": raw[:300]}
    trace = list(state["trace"])
    kind = obj.get("action")
    tool_name = obj.get("tool") if kind != "final" else "final"
    trace.append({"step": state["step"] + 1, "action": tool_name,
                  "args": obj.get("args", {}), "thought": obj.get("thought", ""), "result": None})
    step = state["step"] + 1
    if kind == "final":
        return {"trace": trace, "step": step, "done": True, "answer": obj.get("answer", "")}
    return {"trace": trace, "step": step, "done": False}

def act_node(state: AgentState):
    last = state["trace"][-1]
    action = last.get("action")
    args = last.get("args") or {}
    t0 = time.time()
    try:
        if action == "search_jobs":
            result = A.tool_search_jobs(args.get("query", state["question"]), args.get("k", 5))
        elif action == "market_stats":
            result = A.tool_market_stats(args.get("field", "all"))
        elif action == "parse_resume":
            result = A.tool_parse_resume(args.get("path", ""))
        elif action == "gap_analysis":
            result = A.tool_gap_analysis(args.get("query", state["question"]), state["resume"])
        else:
            result = {"error": "unknown action: " + str(action)}
    except Exception as e:
        result = {"error": str(e)}
    ms = round((time.time() - t0) * 1000, 1)
    trace = list(state["trace"])
    trace[-1] = dict(trace[-1], result=result, tool_ms=ms)
    return {"trace": trace}

def route(state: AgentState):
    if state["done"] or state["step"] >= MAX_STEPS:
        return "end"
    return "act"

def build_graph():
    g = StateGraph(AgentState)
    g.add_node("plan", plan_node)
    g.add_node("act", act_node)
    g.set_entry_point("plan")
    g.add_conditional_edges("plan", route, {"act": "act", "end": END})
    g.add_edge("act", "plan")
    return g.compile()

GRAPH = None
def get_graph():
    global GRAPH
    if GRAPH is None:
        GRAPH = build_graph()
    return GRAPH

def run(question, resume="", history=None):
    g = get_graph()
    init = {"question": question, "resume": resume or "", "history": history or [],
            "trace": [], "step": 0, "done": False, "answer": ""}
    out = g.invoke(init)
    return out.get("answer", ""), out.get("trace", [])

if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "深圳 AI Agent 岗位要求什么经验"
    ans, trace = run(q)
    print("回答:", ans[:300])
    print("步数:", len(trace))
