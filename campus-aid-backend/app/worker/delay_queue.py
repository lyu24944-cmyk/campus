"""
ZSET 延迟队列消费者 — 超时任务过期处理
铁律 #3：只有 Worker 操作 ZSET，API 层绝不碰。

核心并发安全：
  拿到 task_id 后，第一步 ZREM 抢占处理权。
  只有 ZREM 返回 > 0 才继续查 DB，绝不可先查 DB 再删 Redis。

DB 状态流转：
  UPDATE tasks SET status='expired' WHERE id=? AND status='pending'
  仅 rowcount > 0 时发送 Pub/Sub 超时通知。
"""

import asyncio
import json
import logging
import time

from redis.asyncio import Redis
from sqlalchemy import update

from app.core.config import get_settings
from app.core.database import async_session_factory
from app.core.redis import get_redis
from app.models.task import Task

logger = logging.getLogger(__name__)
_settings = get_settings()

# ── Pub/Sub 频道前缀（与 pubsub_router 一致）──
_WS_CHANNEL_PREFIX = "ws:user:"

# ── 每次从 ZSET 拉取的最大条数 ──
_BATCH_SIZE = 10


async def _expire_one_task(redis: Redis, task_id: int) -> None:
    """
    处理单条超时任务：
    1. DB 事务：UPDATE status='expired' WHERE status='pending'
    2. 发 Pub/Sub 超时通知给发布者
    """
    async with async_session_factory() as db:
        async with db.begin():
            stmt = (
                update(Task)
                .where(Task.id == task_id, Task.status == "pending")
                .values(status="expired")
                .returning(Task.publisher_id)
            )
            result = await db.execute(stmt)
            row = result.one_or_none()

        if row is None:
            # 状态已非 pending（被接单 / 已取消等），跳过
            logger.info(
                "Task %d not in 'pending' status, skip expiration",
                task_id,
            )
            return

        publisher_id: int = row[0]

    # ── 通过 Pub/Sub 通知发布者任务已过期 ──
    notification = json.dumps(
        {
            "type": "task_expired",
            "task_id": task_id,
            "message": "您的任务已超过截止时间，已自动过期。",
        },
        ensure_ascii=False,
    )
    channel = f"{_WS_CHANNEL_PREFIX}{publisher_id}"
    await redis.publish(channel, notification)
    logger.info(
        "Task %d expired → notified publisher %d via %s",
        task_id,
        publisher_id,
        channel,
    )


async def consume_delay_queue_loop() -> None:
    """
    ZSET 延迟队列消费主循环。
    在 FastAPI lifespan 中以 asyncio.Task 启动。

    每秒轮询一次，使用 ZRANGEBYSCORE 拉取已到期的 task_id，
    然后通过 ZREM 抢占处理权（致命并发防范）。
    """
    logger.info(
        "Delay queue consumer started (ZSET key: %s)",
        _settings.TASK_DEADLINE_ZSET_KEY,
    )
    redis: Redis = await get_redis()

    while True:
        try:
            now = time.time()

            # ── 拉取 score ∈ [0, now] 的 task_id，每次最多 _BATCH_SIZE 条 ──
            members: list[str] = await redis.zrangebyscore(
                _settings.TASK_DEADLINE_ZSET_KEY,
                min=0,
                max=now,
                start=0,
                num=_BATCH_SIZE,
            )

            for member in members:
                task_id = int(member)

                # ⚠️ 致命并发防范：ZREM 抢占处理权
                # 只有 ZREM 返回 > 0 才说明本实例抢到了这条数据
                removed: int = await redis.zrem(
                    _settings.TASK_DEADLINE_ZSET_KEY, member
                )
                if removed == 0:
                    # 已被其他实例抢走，跳过
                    logger.debug(
                        "Task %d already claimed by another worker, skipping",
                        task_id,
                    )
                    continue

                # ── 抢到了，执行过期处理 ──
                try:
                    await _expire_one_task(redis, task_id)
                except Exception:
                    logger.exception(
                        "Error expiring task %d, data already removed from ZSET",
                        task_id,
                    )

            # ── 每秒轮询一次 ──
            await asyncio.sleep(1)

        except asyncio.CancelledError:
            logger.info("Delay queue consumer shutting down")
            break
        except Exception:
            logger.exception("Unexpected error in delay queue consumer loop")
            await asyncio.sleep(1)
