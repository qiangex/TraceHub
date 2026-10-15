"""应用配置。所有配置项均可通过环境变量或 .env 覆盖。"""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "TraceHub"
    api_prefix: str = "/api/v1"
    debug: bool = False

    # 本地时区：决定"今天/本周"这类日历口径，也决定超期判断按哪一天算
    timezone: str = "Asia/Shanghai"

    # 数据库：开发默认 SQLite，生产建议 PostgreSQL
    database_url: str = "sqlite:///./tracehub.db"

    # 认证
    # HS256 建议密钥不短于 32 字节；生产务必通过环境变量覆盖
    secret_key: str = "dev-only-secret-key-change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7

    # 附件
    storage_dir: Path = Path("./data/uploads")
    max_upload_mb: int = 20

    # 跨域
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # AI 接入
    ai_provider: str = "none"  # none | openai
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 60.0

    # 外部系统写入令牌
    ingest_token: str = "dev-ingest-token"

    # 日历订阅令牌（只读）。留空则日历订阅入口关闭
    calendar_token: str = ""

    # 外部工单同步：配了 TICKET_SYNC_URL 才会把本系统的状态变化推出去；不配就是纯本地台账
    ticket_sync_url: str = ""
    ticket_sync_token: str = ""
    ticket_sync_timeout_seconds: float = 3.0

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def ai_enabled(self) -> bool:
        return self.ai_provider != "none" and bool(self.ai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
