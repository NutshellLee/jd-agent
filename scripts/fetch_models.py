#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""下载 jd-agent 需要的本地模型；已存在则跳过。

用法：python scripts/fetch_models.py
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "models")

MODELS_TO_FETCH = [
    ("Qwen/Qwen3-Embedding-0.6B", "modelscope"),
    ("BAAI/bge-reranker-v2-m3", "huggingface"),
]


def has_snapshot(model_id):
    d = os.path.join(MODELS, "models--" + model_id.replace("/", "--"), "snapshots")
    if not os.path.isdir(d):
        return False
    return any(os.listdir(os.path.join(d, s)) for s in os.listdir(d))


def fetch(model_id, backend):
    if backend == "modelscope":
        from modelscope import snapshot_download
        return snapshot_download(model_id, cache_dir=MODELS)
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    from huggingface_hub import snapshot_download
    return snapshot_download(model_id, cache_dir=MODELS)


def main():
    os.makedirs(MODELS, exist_ok=True)
    for model_id, backend in MODELS_TO_FETCH:
        if has_snapshot(model_id):
            print("[skip] %s 已存在" % model_id)
            continue
        print("[fetch] %s (%s)" % (model_id, backend))
        try:
            path = fetch(model_id, backend)
            print("[ok] %s -> %s" % (model_id, path))
        except Exception as e:
            print("[fail] %s: %s" % (model_id, e))
            print("  需要先安装：pip install modelscope huggingface-hub")
            return 1
    print("\n模型就绪。下一步：把 data/ 和 index/ 从备份恢复，再跑 python scripts/chat.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
