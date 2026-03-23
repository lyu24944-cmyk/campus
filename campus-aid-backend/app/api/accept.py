"""
抢单 API — POST /api/tasks/{task_id}/accept
三重防护：隐形风控 → Redis 分布式锁 → PG 乐观锁

铁律 #5：单用户同时进行中订单 <= 3。
铁律 #3：抢单成功后 ZREM 移除延迟队列条目。
"""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.lock import LockNotAcquiredError, WatchdogLock
from app.core.redis import get_redis
from app.models.order import Order
from app.models.task import Task
from app.models.user import User
from app.ws.pubsub_router import broadcast_to_all

logger = logging.getLogger(__name__)
_settings = get_settings()

# ── 风控常量 ──
MAX_ACTIVE_ORDERS = 3
MIN_CREDIT_SCORE = 60

router = APIRouter(prefix="/api/tasks", tags=["orders"])


@router.post(
    "/{task_id}/accept",
    status_code=status.HTTP_201_CREATED,
    summary="抢单（接受任务）",
)
async def accept_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    四重防护顺序：
    0. 信用分拦截：credit_score < 60 → 403
    1. 隐形风控：count(进行中订单) >= 3 → 429
    2. Redis 分布式锁：WatchdogLock 保护抢单临界区
    3. PG 乐观锁：WHERE version = current_version, version += 1
    """
    taker_id = current_user.id

    # ════════════════════════════════════════════
    # 【第零重：信用分拦截】— 最早拦截，零成本
    # ════════════════════════════════════════════
    user_stmt = select(User.credit_score).where(User.id == taker_id)
    user_result = await db.execute(user_stmt)
    credit_score = user_result.scalar_one_or_none()

    if credit_score is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    if credit_score < MIN_CREDIT_SCORE:
        logger.warning(
            "User %d blocked by credit score: %d < %d",
            taker_id, credit_score, MIN_CREDIT_SCORE,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"信用分过低（{credit_score}），账号已被限制接单",
        )

    # ════════════════════════════════════════════
    # 【第一重：隐形风控】— 在抢锁之前就拦截
    # ════════════════════════════════════════════
    active_count_stmt = select(func.count()).where(
        Order.taker_id == taker_id,
        Order.status == "accepted",
    )
    result = await db.execute(active_count_stmt)
    active_count = result.scalar_one()

    if active_count >= MAX_ACTIVE_ORDERS:
        logger.warning(
            "User %d blocked by rate limit: %d active orders",
            taker_id,
            active_count,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"您当前有 {active_count} 个进行中的订单，最多同时接 {MAX_ACTIVE_ORDERS} 单",
        )

    # ════════════════════════════════════════════
    # 【第二重：Redis 分布式锁 + 看门狗】
    # ════════════════════════════════════════════
    lock_key = f"lock:accept:task:{task_id}"
    try:
        async with WatchdogLock(redis, lock_key):
            # ════════════════════════════════════
            # 【第三重：PG 乐观锁】
            # ════════════════════════════════════

            # ── 1. 加载任务（不加行锁，乐观锁靠 version 校验）──
            task_stmt = select(Task).where(Task.id == task_id)
            task_result = await db.execute(task_stmt)
            task = task_result.scalar_one_or_none()

            if task is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="任务不存在",
                )

            if task.status != "pending":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"任务当前状态为 '{task.status}'，无法接单",
                )

            # ── 2. 乐观锁更新：WHERE version = current_version ──
            current_version = task.version
            update_stmt = (
                update(Task)
                .where(Task.id == task_id, Task.version == current_version)
                .values(
                    status="accepted",
                    version=current_version + 1,
                )
            )
            update_result = await db.execute(update_stmt)

            if update_result.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="抢单冲突，该任务已被其他用户接走",
                )

            # ── 3. 创建 Order 记录 ──
            order = Order(
                task_id=task_id,
                taker_id=taker_id,
                status="accepted",
            )
            db.add(order)

            # ── 4. ZREM：从延迟队列移除已接任务 ──
            removed = await redis.zrem(
                _settings.TASK_DEADLINE_ZSET_KEY,
                str(task_id),
            )
            logger.info(
                "Task %d accepted by user %d (ZREM=%d, version %d→%d)",
                task_id,
                taker_id,
                removed,
                current_version,
                current_version + 1,
            )

            # ── 5. 提交事务 ──
            await db.commit()

            # ── 6. 广播大厅更新（任务被接走）──
            try:
                await broadcast_to_all(json.dumps({"type": "task_hall_update", "action": "task_taken"}))
            except Exception:
                logger.warning("Failed to broadcast task_hall_update")

            return {
                "task_id": task_id,
                "taker_id": taker_id,
                "status": "accepted",
                "message": "抢单成功",
            }

    except LockNotAcquiredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该任务正在被其他用户抢单中，请稍后重试",
        )
