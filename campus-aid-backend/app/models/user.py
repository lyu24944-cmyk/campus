"""
User 模型 — 双通道认证
主登录：student_id + password
辅助：email（可选，用于找回密码）
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, SmallInteger, String, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    student_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False, comment="学号，主登录凭证"
    )
    email: Mapped[Optional[str]] = mapped_column(
        String(100), unique=True, nullable=True, comment="邮箱，找回密码用（可选）"
    )
    password_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="bcrypt 哈希"
    )
    nickname: Mapped[str] = mapped_column(
        String(50), nullable=False, default="新用户"
    )
    credit_score: Mapped[int] = mapped_column(
        SmallInteger, default=100, comment="信用分 0-100"
    )
    balance_cent: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="钱包余额（单位：分）"
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        comment="注册时间",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} student_id={self.student_id}>"
