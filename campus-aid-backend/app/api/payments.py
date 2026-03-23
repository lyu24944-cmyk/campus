"""
支付 API — POST /api/tasks/{task_id}/pay-deposit
模拟支付 20% 定金，支付成功后任务上架。
"""

import json
import logging
import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.payment import Payment
from app.models.task import Task
from app.models.user import User
from app.ws.pubsub_router import broadcast_to_all

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["payments"])

# ── 常量 ──
DEPOSIT_RATE = 0.20        # 定金比例：20%
COMMISSION_RATE = 0.10     # 平台佣金比例：10%


@router.post(
    "/{task_id}/pay-deposit",
    status_code=status.HTTP_200_OK,
    summary="支付定金（模拟）",
)
async def pay_deposit(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    模拟支付 20% 定金：
    - 校验 task 存在 + status == pending_payment + 当前用户是发布者
    - 创建 Payment(deposit) 记录
    - 将 task.status 流转为 pending（上架大厅）
    """
    # ── 1. 加载 Task（行锁）──
    stmt = select(Task).where(Task.id == task_id).with_for_update()
    result = await db.execute(stmt)
    task = result.scalar_one_or_none()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="任务不存在",
        )

    # ── 2. 身份校验 ──
    if task.publisher_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有发单人才能支付定金",
        )

    # ── 3. 状态校验 ──
    if task.status != "pending_payment":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"任务当前状态为 '{task.status}'，无法支付定金",
        )

    # ── 4. 计算定金金额 ──
    deposit_cent = math.ceil(task.price_cent * DEPOSIT_RATE)

    # ── 5. 创建支付记录 ──
    payment = Payment(
        task_id=task_id,
        user_id=current_user.id,
        amount_cent=deposit_cent,
        type="deposit",
        status="paid",
    )
    db.add(payment)

    # ── 6. 任务上架 ──
    task.status = "pending"

    await db.commit()

    logger.info(
        "Task %d deposit paid by user %d: ¥%.2f (20%% of ¥%.2f)",
        task_id,
        current_user.id,
        deposit_cent / 100,
        task.price_cent / 100,
    )

    # ── 广播通知所有在线用户：大厅有新任务 ──
    try:
        await broadcast_to_all(json.dumps({"type": "task_hall_update", "action": "new_task"}))
    except Exception:
        logger.warning("Failed to broadcast task_hall_update")

    return {
        "task_id": task_id,
        "deposit_amount_cent": deposit_cent,
        "deposit_amount_yuan": round(deposit_cent / 100, 2),
        "task_status": "pending",
        "message": f"定金 ¥{deposit_cent / 100:.2f} 支付成功，任务已上架",
    }
