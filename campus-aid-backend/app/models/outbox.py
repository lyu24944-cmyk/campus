"""
EventOutbox 模型 — 本地消息表（阅后即焚版）
铁律 #2：绝对没有 status 字段。处理成功 → 物理 DELETE。
铁律 #3：payload 必须包含 deadline，Worker 审核通过后才 ZADD。
"""

from datetime import datetime

from sqlalchemy import BigInteger, Index, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class EventOutbox(Base):
    __tablename__ = "event_outbox"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="事件类型: moderate_task / send_notification / ...",
    )
    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment='必须包含 deadline! 示例: {"task_id": 1, "title": "...", "deadline": "..."}',
    )
    retry_count: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=3)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ⚠️ 注意：绝对没有 status 字段！
    # 表中只有"待处理"和"重试中"的记录。
    # 成功 → DELETE，失败超限 → retry_count >= max_retries 作为死信保留。

    __table_args__ = (
        Index("idx_outbox_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<EventOutbox id={self.id} type={self.event_type} retries={self.retry_count}>"
