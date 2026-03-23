"""
FastAPI API 节点入口 — 纯 API + WebSocket Pub/Sub
铁律 #1：API 节点绝对无状态，不准用 BackgroundTasks。
Worker 消费者由 worker_main.py 独立进程运行。
"""

import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings

# from app.api.tasks import router as tasks_router
from app.api.products_read import router as products_read_router
from app.api.auth import router as auth_router
# from app.api.accept import router as accept_router
from app.api.orders import router as orders_router
from app.api.upload import router as upload_router
from app.api.products import router as products_router
# from app.api.payments import router as payments_router
from app.core.database import engine
from app.core.redis import close_redis
from app.ws.pubsub_router import router as ws_router, pubsub_listener

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    API 节点生命周期：
    Startup  → 启动 Redis Pub/Sub 监听协程（WebSocket 推送用）
    Shutdown → cancel Pub/Sub Task → dispose engine → aclose redis
    """
    # ── Startup ──
    # 自动建表（开发环境方便，生产建议用 Alembic 迁移）
    import app.models  # noqa: F401 — 确保所有模型被导入到 metadata
    from app.models.base import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured")

    logger.info("Starting Pub/Sub listener...")
    pubsub_task = asyncio.create_task(pubsub_listener())

    yield

    # ── Shutdown: 优雅清理 ──
    logger.info("Shutting down API node...")

    # 1. 取消 Pub/Sub 协程
    pubsub_task.cancel()
    try:
        await pubsub_task
    except asyncio.CancelledError:
        pass

    # 2. 关闭 DB 引擎连接池
    await engine.dispose()
    logger.info("DB engine disposed")

    # 3. 关闭 Redis 连接池
    await close_redis()
    logger.info("Redis closed, API node cleanup complete")


_settings = get_settings()

app = FastAPI(
    title="校园互助平台 API",
    version="0.7.0",
    lifespan=lifespan,
)

# ── CORS：allow_credentials=True 时严禁 origins=["*"] ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=[_settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 挂载所有 API 路由 ──
app.include_router(auth_router)
# app.include_router(tasks_router)
app.include_router(products_read_router)
# app.include_router(accept_router)
app.include_router(orders_router)
app.include_router(upload_router)
app.include_router(products_router)
# app.include_router(payments_router)
app.include_router(ws_router)


@app.get("/health", tags=["system"])
async def health_check() -> dict:
    return {"status": "ok", "node": "api"}
