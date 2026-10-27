"""模型调用审计与用量统计。"""

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class AiCallLog(Base, TimestampMixin):
    """一次模型请求尝试；同一业务请求切换备用模型时共享 request_id。"""

    __tablename__ = "ai_call_log"
    __table_args__ = (
        Index("ix_ai_call_log_created_at", "created_at"),
        Index("ix_ai_call_log_provider_created", "provider_id", "created_at"),
        Index("ix_ai_call_log_model_created", "model", "created_at"),
        Index("ix_ai_call_log_success_created", "success", "created_at"),
        Index("ix_ai_call_log_request_attempt", "request_id", "attempt"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # request_id 的单列索引是多余的：ix_ai_call_log_request_attempt 已以它作为前导列。
    request_id: Mapped[str] = mapped_column(String(40), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )
    usage_scene: Mapped[str] = mapped_column(String(64), default="general", nullable=False, index=True)
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("ai_provider.id", ondelete="SET NULL"), nullable=True
    )
    provider_name: Mapped[str] = mapped_column(String(128), nullable=False)
    model: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    call_type: Mapped[str] = mapped_column(String(24), default="business", nullable=False, index=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", lazy="joined")

    @property
    def user_name(self) -> str | None:
        return self.user.display_name if self.user else None
