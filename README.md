# jd-agent

用 1535 条深圳 AI 岗位 JD 做求职分析：一句话找岗位、拆解岗位要求并比对简历、市场能力统计。

**项目完整说明、评测记录、路线图全部在 [ROADMAP.md](ROADMAP.md)。**

快速开始：

```bash
pip install -r requirements.txt
python scripts/chat.py        # 单进程交互会话，不起服务、不占端口
```

首次提问会加载本地向量模型，约 10 秒。

## 数据与模型

- 模型：`python scripts/fetch_models.py`（已存在会跳过；需要 modelscope、huggingface_hub）
- 数据：`data/` 与 `index/` 不随仓库分发（JD 为个人抓取），换机器时从备份复制这两个目录。
- 评测：`python scripts/eval_answer.py --set data/eval_answer_holdout.json`
- 自检：`python scripts/check_env.py`（依赖、模型、数据、索引四项）

## MCP server（stdio）

把 4 个工具（search_jobs / market_stats / gap_analysis / parse_resume）暴露给支持 MCP 的客户端，走标准输入输出，不开端口。

```json
{
  "mcpServers": {
    "jd-agent": {
      "command": "D:\\Python310\\python.exe",
      "args": ["D:\\Study\\projects\\jd-agent\\scripts\\mcp_server.py"]
    }
  }
}
```

首次调用会加载 embedding 与 rerank 模型（约 30 秒），之后每次检索 1 到 2 秒。

## 本地统计

```bash
python scripts/report.py            # 延迟分位 + 最新评测分数
python scripts/report.py --days 7   # 只看最近 7 天
```

读 `data/traces.jsonl` 和 `data/eval_*.json`，不开服务、不占端口。

## 检索开关

- 默认混合检索：稠密 + BM25 + chunk 三路 RRF。
- `JD_HYBRID=0`：回退纯稠密（消融用）。
- `JD_NO_BM25=1`：去掉 BM25，保留稠密 + chunk。


## 合规与数据说明

- 本仓库不包含任何招聘平台的原始数据，也不包含抓取脚本。
- 数据需自行准备，格式为 data/jd_final_new.json，数组，每项字段：
  url / company / title / salary / exp / edu / area / jd
- 本项目用途是个人求职分析：仅本地运行，不对外提供数据或服务。
- 使用任何平台数据前，请自行确认该平台条款与当地法规。
