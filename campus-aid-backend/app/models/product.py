"""
Product 模型 — 二手商品表
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

from app.models.base import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    seller_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="卖家 user.id")
    category: Mapped[str] = mapped_column(String(30), nullable=False, comment="商品分类")
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_cent: Mapped[int] = mapped_column(Integer, nullable=False, comment="价格，单位：分")
    images: Mapped[list | dict | None] = mapped_column(JSONB, nullable=True, comment="多图URL")
    condition: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="成色")
    exchange_location: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="交易地点")
    
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending_review",
        index=True,
        comment="pending_review / on_sale / locked / sold_out / off_shelf",
    )
    
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="乐观锁版本号")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<Product id={self.id} status={self.status}>"
