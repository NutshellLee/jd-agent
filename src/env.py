# -*- coding: utf-8 -*-
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def load_env():
    p = ROOT / ".env"
    if not p.exists():
        raise SystemExit(f"缺少 {p}，请复制 .env.example 为 .env 并填入 DEEPSEEK_API_KEY")
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())
    return os.environ

def get(name, default=None):
    load_env()
    val = os.environ.get(name, default)
    if val is None:
        raise SystemExit(f".env 里缺少 {name}")
    return val
