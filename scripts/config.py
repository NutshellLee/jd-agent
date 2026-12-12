# -*- coding: utf-8 -*-
"""统一配置：路径、模型与 embedding 设置，支持环境变量覆盖"""
import os, glob

# 项目根目录（scripts 的上一级）
ROOT = os.environ.get("JD_AGENT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 旧模型（生成/兼容用）：bge-m3，本地已下载可设 BGE_M3_PATH
MODEL_PATH = os.environ.get("BGE_M3_PATH") or "BAAI/bge-m3"

# Embedding 模型：qwen（Qwen3-Embedding-0.6B，默认）或 bge（bge-m3）
EMBED_KIND = os.environ.get("EMBED_KIND") or "qwen"
EMBED_MODEL = os.environ.get("EMBED_MODEL") or (
    "Qwen/Qwen3-Embedding-0.6B" if EMBED_KIND == "qwen" else "BAAI/bge-m3"
)

def _local_snapshot(name):
    """在项目 models/ 下找 hf 布局的本地快照"""
    pats = os.path.join(ROOT, "models", "models--" + name.replace("/", "--"), "snapshots", "*")
    hits = sorted(glob.glob(pats))
    return hits[0] if hits else ""

EMBED_PATH = os.environ.get("EMBED_PATH") or _local_snapshot(EMBED_MODEL) or EMBED_MODEL
