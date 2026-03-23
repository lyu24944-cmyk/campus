"""
发单 API — POST /api/tasks
发单后状态为 pending_payment，前端引导支付 20% 定金后任务上架。
"""

import logging
import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import TaskCreate
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.task import Task
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

# ── 定金比例 ──
DEPOSIT_RATE = 0.20


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="发布新任务（需支付定金后上架）",
)
async def create_task(
    body: TaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    创建任务，状态初始为 pending_payment。
    前端拿到 task_id 和 deposit_amount 后弹出支付弹窗，
    确认支付后调用 POST /api/tasks/{task_id}/pay-deposit 完成上架。
    """
    task = Task(
        publisher_id=current_user.id,
        category=body.category,
        title=body.title,
        description=body.description,
        price_cent=body.price_cent,
        pickup_location=body.pickup_location,
        delivery_location=body.delivery_location,
        deadline=body.deadline,
        status="pending_payment",
    )

    try:
        db.add(task)
        await db.commit()
        await db.refresh(task)
        logger.info("Task %d created by user %d (pending_payment)", task.id, current_user.id)
    except Exception:
        logger.exception("Failed to create task")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="任务创建失败，请稍后重试",
        )

    deposit_cent = math.ceil(body.price_cent * DEPOSIT_RATE)

    return {
        "id": task.id,
        "status": task.status,
        "deposit_amount_cent": deposit_cent,
        "deposit_amount_yuan": round(deposit_cent / 100, 2),
        "created_at": task.created_at.isoformat(),
    }
