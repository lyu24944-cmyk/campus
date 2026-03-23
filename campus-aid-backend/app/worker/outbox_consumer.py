"""
Outbox 消费者 — 后台消费协程
铁律 #2：处理成功 → 物理 DELETE（阅后即焚）。
铁律 #3：只有本 Worker 才能 ZADD，API 绝不碰 ZSET。
"""

import asyncio
import logging
from datetime import datetime, timezone

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import async_session_factory
from app.core.redis import get_redis
from app.models.outbox import EventOutbox
from app.models.task import Task

logger = logging.getLogger(__name__)
_settings = get_settings()


async def _mock_llm_moderate(payload: dict) -> str:
    """
    模拟 LLM 内容审核（阶段二占位）。
    实际场景替换为真实 LLM / 第三方审核 API 调用。
    """
    await asyncio.sleep(1)
    return "safe"


async def _process_moderate_task(
    db: AsyncSession,
    redis: Redis,
    event: EventOutbox,
) -> None:
    """
    处理 moderate_task 事件：
    1. 调用 LLM 审核
    2. safe + 未过期 → status=pending + ZADD
    3. safe + 已过期 → status=expired
    4. unsafe → status=rejected
    """
    task_id: int = event.payload["task_id"]
    deadline_str: str = event.payload["deadline"]
    deadline = datetime.fromisoformat(deadline_str)

    # ── 1. 模拟 LLM 审核 ──
    verdict = await _mock_llm_moderate(event.payload)

    # ── 2. 加载 Task（带行锁防止并发修改）──
    stmt = select(Task).where(Task.id == task_id).with_for_update()
    result = await db.execute(stmt)
    task = result.scalar_one_or_none()

    if task is None:
        logger.warning("Task %d not found, deleting orphan outbox event %d", task_id, event.id)
        return

    now = datetime.now(timezone.utc)

    if verdict == "safe":
        if deadline.astimezone(timezone.utc) > now:
            # ── 审核通过 + 未过期 → 上架 + ZADD 启动倒计时 ──
            task.status = "pending"
            deadline_ts = deadline.astimezone(timezone.utc).timestamp()
            await redis.zadd(
                _settings.TASK_DEADLINE_ZSET_KEY,
                {str(task_id): deadline_ts},
            )
            logger.info(
                "Task %d approved → pending, ZADD deadline %.0f", task_id, deadline_ts
            )
        else:
            # ── 审核通过但 deadline 已过 → 直接过期 ──
            task.status = "expired"
            logger.info("Task %d approved but deadline already passed → expired", task_id)
    else:
        # ── 审核不通过 → 拒绝 ──
        task.status = "rejected"
        logger.info("Task %d moderation failed (%s) → rejected", task_id, verdict)


async def _handle_one_event(db: AsyncSession, redis: Redis) -> bool:
    """
    从 Outbox 拉取一条待处理事件并执行。

    返回 True 表示处理了一条，False 表示队列为空。
    使用 FOR UPDATE SKIP LOCKED 保证多 Worker 安全并发。
    """
    stmt = (
        select(EventOutbox)
        .where(EventOutbox.retry_count < EventOutbox.max_retries)
        .order_by(EventOutbox.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    result = await db.execute(stmt)
    event = result.scalar_one_or_none()

    if event is None:
        return False

    try:
        # ── 分发处理 ──
        if event.event_type == "moderate_task":
            await _process_moderate_task(db, redis, event)
        else:
            logger.warning("Unknown event_type: %s (event %d)", event.event_type, event.id)

        # ── 铁律 #2：处理成功 → 物理删除 ──
        await db.delete(event)
        await db.commit()
        return True

    except Exception:
        await db.rollback()
        logger.exception("Error processing outbox event %d", event.id)

        # ── 重试计数 + 1，记录错误信息 ──
        try:
            async with db.begin():
                event.retry_count += 1
                import traceback

                event.error_message = traceback.format_exc()[-500:]
                if event.retry_count >= event.max_retries:
                    logger.error(
                        "Outbox event %d reached max retries (%d), marking as dead letter",
                        event.id,
                        event.max_retries,
                    )
        except Exception:
            logger.exception("Failed to update retry count for outbox event %d", event.id)

        return True


async def consume_outbox_loop() -> None:
    """
    Outbox 消费主循环。
    在 FastAPI lifespan 中作为后台 Task 启动。
    """
    logger.info("Outbox consumer started (poll interval: %.1fs)", _settings.OUTBOX_POLL_SECONDS)
    redis = await get_redis()

    while True:
        try:
            async with async_session_factory() as db:
                processed = await _handle_one_event(db, redis)

            if not processed:
                # 队列为空，等待下一次轮询
                await asyncio.sleep(_settings.OUTBOX_POLL_SECONDS)

        except asyncio.CancelledError:
            logger.info("Outbox consumer shutting down")
            break
        except Exception:
            logger.exception("Unexpected error in outbox consumer loop")
            await asyncio.sleep(_settings.OUTBOX_POLL_SECONDS)
