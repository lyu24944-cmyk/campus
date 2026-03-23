"""
Payment 模型 — 支付记录表
支持定金（deposit）、佣金（commission）、结算（settlement）三种类型。
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="关联 task.id")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="付款者 user.id")
    amount_cent: Mapped[int] = mapped_column(Integer, nullable=False, comment="金额，单位：分")
    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="deposit(定金) / commission(平台佣金) / settlement(结算给接单人)",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="paid",
        comment="paid / refunded",
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    def __repr__(self) -> str:
        return f"<Payment id={self.id} task_id={self.task_id} type={self.type} amount={self.amount_cent}>"
