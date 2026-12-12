#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP server 冒烟测试：initialize → tools/list → tools/call(market_stats)。

用法: python scripts/test_mcp.py
"""
import json
import os
import subprocess
import sys

PY = sys.executable
SRV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")


def main():
    p = subprocess.Popen([PY, "-X", "utf8", SRV], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)

    def send(obj):
        p.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        p.stdin.flush()

    def recv():
        line = p.stdout.readline()
        return json.loads(line) if line.strip() else None

    ok = True
    send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}})
    r = recv()
    print("initialize:", r["result"]["serverInfo"])
    ok &= r["result"]["serverInfo"]["name"] == "jd-agent"

    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    r = recv()
    names = [t["name"] for t in r["result"]["tools"]]
    print("tools:", names)
    ok &= names == ["search_jobs", "market_stats", "gap_analysis", "parse_resume"]

    send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
          "params": {"name": "market_stats", "arguments": {"keyword": "Agent"}}})
    r = recv()
    text = r["result"]["content"][0]["text"]
    print("market_stats:", text[:120].replace("\n", " "))
    ok &= (not r["result"]["isError"]) and any(ch.isdigit() for ch in text)

    p.stdin.close()
    p.terminate()
    print("RESULT", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
