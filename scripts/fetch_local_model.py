#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""下载本地 LLM 权重（ModelScope）供 JD_LLM_BACKEND=local 使用。

用法:
  python fetch_local_model.py --repo Qwen/Qwen3-14B-GGUF --pattern "*Q4_K_M.gguf"
默认: Qwen/Qwen2.5-14B-Instruct-GGUF 的 q4_k_m 分片。
已存在的文件会跳过/续传。
"""
import argparse, os, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEST = os.environ.get("JD_LOCAL_MODEL_DIR") or r"D:\Study\projects\voice-rag\models"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="Qwen/Qwen2.5-14B-Instruct-GGUF")
    ap.add_argument("--pattern", default="*q4_k_m*")
    ap.add_argument("--dest", default=DEST)
    args = ap.parse_args()
    from modelscope import snapshot_download
    p = snapshot_download(args.repo, cache_dir=args.dest, allow_file_pattern=args.pattern)
    print("DONE", p)


if __name__ == "__main__":
    main()
