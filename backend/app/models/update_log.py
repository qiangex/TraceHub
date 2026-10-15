"""跟进记录 / 活动时间线。"""

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow
from app.models.enums import LogKind

JSONType = JSON().with_variant(JSONB, "postgresql")


class UpdateLog(Base, TimestampMixin):
    __tablename__ = "update_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String(24), default=LogKind.COMMENT, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    # 结构化补充信息，例如 {"from": "pending", "to": "in_progress"}
    meta: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)

    item = relationship("Item", back_populates="logs")
    author = relationship("User", lazy="joined")
