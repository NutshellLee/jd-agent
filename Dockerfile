# jd-agent 服务镜像（HTTP 层）
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY scripts/ scripts/
COPY index/ index/
COPY data/ data/

ENV JD_AGENT_ROOT=/app
ENV JD_CACHE_MAX=512
ENV JD_AGENT_CONCURRENCY=8

EXPOSE 8000

# 模型不打进镜像，用卷挂载：
#   docker run -p 8000:8000 -v $(pwd)/models:/app/models -e DEEPSEEK_API_KEY=xxx jd-agent
# 未在本机验证（本机无 Docker），验证状态以 ROADMAP §二十二 为准。
CMD ["python", "-X", "utf8", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "scripts"]
