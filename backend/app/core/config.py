"""应用配置。所有配置项均可通过环境变量或 .env 覆盖。"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STORAGE_DIR = PROJECT_ROOT / "data" / "uploads"


class Settings(BaseSettings):
    # 本地后端和 docker compose 共用仓库根目录的 .env；容器内仍由 compose 注入环境变量。
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore", case_sensitive=False)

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

    # 文件存储：业务层只保存相对对象键，本地后端用于开发，后续可接对象存储适配器。
    storage_dir: Path = DEFAULT_STORAGE_DIR
    storage_backend: str = "local"
    max_upload_mb: int = 20

    # 资料库：只保留运行模式与模型缓存目录，其余处理策略固定在 core/library_policy.py。
    library_inline_processing: bool = True
    library_embedding_cache_dir: Path | None = None

    # 跨域
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # 模型配置里保存的 API Key 用它加密；留空时从 SECRET_KEY 派生，轮换 SECRET_KEY 前请先迁移密钥。
    ai_config_encryption_key: str = ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("storage_dir", mode="before")
    @classmethod
    def _resolve_storage_dir(cls, value: object) -> Path:
        if value in (None, ""):
            return DEFAULT_STORAGE_DIR
        return _project_path(value)

    @field_validator("library_embedding_cache_dir", mode="before")
    @classmethod
    def _resolve_cache_dir(cls, value: object) -> Path | None:
        if value in (None, ""):
            return None
        return _project_path(value)

def _project_path(value: object) -> Path:
    """相对路径统一按仓库根目录解析，避免随启动目录变化。"""
    path = Path(str(value)).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
