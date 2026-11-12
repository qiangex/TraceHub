"""AI 全局调用策略。"""

from sqlalchemy import Boolean, CheckConstraint, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class AiSetting(Base, TimestampMixin):
    """单行配置：所有模型共用的超时、审计与正文截断策略。"""

    __tablename__ = "ai_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_ai_settings_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    total_timeout_seconds: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    log_capture_bodies: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    log_body_max_chars: Mapped[int] = mapped_column(Integer, default=100_000, nullable=False)
