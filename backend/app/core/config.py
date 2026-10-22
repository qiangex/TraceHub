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

    # 数据库：PostgreSQL 16 + pgvector（容器见仓库根目录 docker-compose.yml）。
    # 默认值对齐本地容器；生产用环境变量或 .env 覆盖。
    database_url: str = "postgresql+psycopg://tracehub:tracehub@127.0.0.1:55432/tracehub"

    # 认证
    # HS256 建议密钥不短于 32 字节；生产务必通过环境变量覆盖
    secret_key: str = "dev-only-secret-key-change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7

    # 首次初始化账号：只在数据库还没有该账号时创建，不参与任何运行时授权。
    bootstrap_admin_username: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_display_name: str = "管理员"
    bootstrap_admin_role_name: str = "系统管理员"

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
    # 外部接入写入时间线时归属的账号；留空则使用第一个启用账号
    integration_actor_username: str = ""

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
    def ai_enabled(self) -> bool:
        return self.ai_provider != "none" and bool(self.ai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
