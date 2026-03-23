"""
WalletFlow 模型 — 钱包流水表
"""

from datetime import datetime

from sqlalchemy import BigInteger, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class WalletFlow(Base):
    __tablename__ = "wallet_flows"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="用户 user.id")
    amount_cent: Mapped[int] = mapped_column(Integer, nullable=False, comment="变动金额（正负值）")
    flow_type: Mapped[str] = mapped_column(String(20), nullable=False, comment="pay / income / refund")
    order_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="关联订单的 ID")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    def __repr__(self) -> str:
        return f"<WalletFlow id={self.id} user_id={self.user_id} amount={self.amount_cent}>"
