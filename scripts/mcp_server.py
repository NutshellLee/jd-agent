#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""jd-agent MCP server（stdio）：把 4 个工具暴露给 MCP 客户端，不开端口。

用法（客户端配置）：
  command: D:\Python310\python.exe
  args: ["D:\Study\projects\jd-agent\scripts\mcp_server.py"]

stdout 只输出 JSON-RPC 消息，日志一律走 stderr。
"""
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agent  # noqa: E402

SERVER_INFO = {"name": "jd-agent", "version": "0.1.0"}
PROTOCOL_VERSION = "2024-11-05"

SCHEMAS = {
    "search_jobs": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "一句岗位描述或求职意向"},
            "k": {"type": "integer", "description": "返回条数，默认 5", "default": 5},
        },
        "required": ["query"],
    },
    "market_stats": {
        "type": "object",
        "properties": {
            "field": {"type": "string", "description": "salary|skills|edu|area|exp|all"},
            "keyword": {"type": "string", "description": "单个关键词全库命中数"},
            "keywords": {"type": "array", "items": {"type": "string"}, "description": "多关键词并集去重计数"},
            "salary_exact": {"type": "string", "description": "精确薪资字段，如 20-40K"},
            "filters": {"type": "object", "description": "精确过滤，如 {\"edu\":\"硕士\",\"area\":\"南山区\"}"},
        },
    },
    "gap_analysis": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "岗位描述"},
            "resume": {"type": "string", "description": "简历文本"},
        },
        "required": ["query"],
    },
    "parse_resume": {
        "type": "object",
        "properties": {"path": {"type": "string", "description": "简历文件路径"}},
        "required": ["path"],
    },
}


def tool_list():
    return [
        {"name": name, "description": agent.TOOLS.get(name, ""), "inputSchema": SCHEMAS.get(name, {"type": "object"})}
        for name in agent.TOOLS
    ]


def call_tool(name, arguments):
    fn = agent.TOOL_FN.get(name)
    if fn is None:
        raise ValueError("unknown tool: " + name)
    result = fn(**arguments)
    if isinstance(result, str):
        text = result
    else:
        text = json.dumps(result, ensure_ascii=False, indent=1)
    return {"content": [{"type": "text", "text": text}], "isError": False}


def dispatch(req):
    method = req.get("method")
    rid = req.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }}
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tool_list()}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            return {"jsonrpc": "2.0", "id": rid, "result": call_tool(name, args)}
        except Exception as e:
            print("tool error: " + traceback.format_exc(), file=sys.stderr, flush=True)
            return {"jsonrpc": "2.0", "id": rid,
                    "result": {"content": [{"type": "text", "text": "调用失败: " + str(e)}], "isError": True}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found: " + str(method)}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            print("bad json: " + line[:200], file=sys.stderr, flush=True)
            continue
        resp = dispatch(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
