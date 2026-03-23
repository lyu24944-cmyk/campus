# ============================================
# 生产级 Dockerfile — Python 3.11 slim
# 多阶段思路：先装依赖，再拷源码（利用缓存层）
# ============================================

FROM python:3.11-slim AS base

# ── 1. 日志实时输出（Docker logs 必须）──
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# ── 2. 系统依赖（asyncpg 需要 libpq）──
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

# ── 3. 先装 Python 依赖（利用 Docker 缓存层）──
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── 4. 拷贝源码 ──
COPY . .

# ── 5. 非 root 用户运行 ──
RUN useradd --create-home appuser
USER appuser

# ── 6. 默认入口：API 节点 ──
# Worker 节点通过 docker-compose command 覆盖
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
