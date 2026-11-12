"""OpenAI 兼容模型服务配置。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ai_security import decrypt_api_key, mask_api_key
from app.db.base import Base, TimestampMixin


class AiProvider(Base, TimestampMixin):
    """一个外部或本地的 OpenAI 兼容模型服务。"""

    __tablename__ = "ai_providers"
    __table_args__ = (
        Index(
            "uq_ai_providers_role_default",
            "role",
            unique=True,
            postgresql_where=text("role = 'default'"),
        ),
        Index(
            "uq_ai_providers_role_fallback",
            "role",
            unique=True,
            postgresql_where=text("role = 'fallback'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    provider_type: Mapped[str] = mapped_column(String(16), default="external", nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    available_models: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    role: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=2048, server_default="2048", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    last_test_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_test_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    last_test_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_test_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def has_api_key(self) -> bool:
        """是否已保存模型 API Key。"""
        return bool(self.api_key_encrypted)

    @property
    def api_key_masked(self) -> str | None:
        """脱敏后的模型 API Key。"""
        return mask_api_key(decrypt_api_key(self.api_key_encrypted))
