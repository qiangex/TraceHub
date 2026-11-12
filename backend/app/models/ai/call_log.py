"""模型调用审计与用量统计。"""

from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class AiCallLog(Base, TimestampMixin):
    """一次模型请求尝试；同一业务请求切换备用模型时共享 request_id。"""

    __tablename__ = "ai_call_logs"
    __table_args__ = (
        Index("ix_ai_call_logs_created_at", "created_at"),
        Index("ix_ai_call_logs_provider_created", "provider_id", "created_at"),
        Index("ix_ai_call_logs_model_created", "model", "created_at"),
        Index("ix_ai_call_logs_requested_model_created", "requested_model", "created_at"),
        Index("ix_ai_call_logs_success_created", "success", "created_at"),
        Index("ix_ai_call_logs_request_attempt", "request_id", "attempt"),
        Index("ix_ai_call_logs_upstream_request_id", "upstream_request_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # request_id 的单列索引是多余的：ix_ai_call_logs_request_attempt 已以它作为前导列。
    request_id: Mapped[str] = mapped_column(String(40), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )
    usage_scene: Mapped[str] = mapped_column(String(64), default="general", nullable=False, index=True)
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="SET NULL"), nullable=True
    )
    provider_name: Mapped[str] = mapped_column(String(128), nullable=False)
    requested_model: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    # 成功时记录上游响应模型；失败时与 requested_model 相同。
    model: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    request_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    request_method: Mapped[str | None] = mapped_column(String(8), nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    upstream_request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_stream: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    finish_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)
    cost_currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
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
        """调用人名称。"""
        return self.user.display_name if self.user else None
