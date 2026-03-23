"""
ProductOrder 模型 — 订单表
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, String, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ProductOrder(Base):
    __tablename__ = "product_orders"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="关联 product.id")
    buyer_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="买家 user.id")
    amount_cent: Mapped[int] = mapped_column(Integer, nullable=False, comment="订单金额，单位：分")
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending_payment",
        comment="pending_payment / paid / delivering / refunding / refunded / completed / cancelled",
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # 针对 buyer_id 且 status = 'pending_payment' 的 PostgreSQL 局部索引
    __table_args__ = (
        Index(
            "idx_product_orders_pending_payment",
            "buyer_id",
            "status",
            postgresql_where=text("status = 'pending_payment'"),
        ),
    )

    def __repr__(self) -> str:
        return f"<ProductOrder id={self.id} product_id={self.product_id} status={self.status}>"
