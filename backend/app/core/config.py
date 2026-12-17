"""应用配置。所有配置项均可通过环境变量或 .env 覆盖。"""

import ipaddress
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STORAGE_DIR = PROJECT_ROOT / "data" / "uploads"
DEFAULT_SECRET_KEY = "dev-only-secret-key-change-me-in-production"
MIN_PROD_SECRET_KEY_LENGTH = 32
WEAK_SECRET_KEYS = {
    "changeme",
    "change-me",
    "dev-only-secret-key-change-me-in-production",
    "password",
    "secret",
    "tracehub",
}


class Settings(BaseSettings):
    """应用运行时配置。"""
    # 本地后端和 docker compose 共用仓库根目录的 .env；容器内仍由 compose 注入环境变量。
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", extra="ignore", case_sensitive=False, hide_input_in_errors=True
    )

    app_name: str = "TraceHub"
    environment: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api/v1"
    debug: bool = False

    # 本地时区：决定"今天/本周"这类日历口径，也决定超期判断按哪一天算
    timezone: str = "Asia/Shanghai"

    database_url: str = Field(repr=False)
    test_database_url: str | None = Field(default=None, repr=False)
    initial_admin_password: str | None = Field(
        default=None,
        repr=False,
        validation_alias=AliasChoices("TRACEHUB_INITIAL_ADMIN_PASSWORD", "initial_admin_password"),
    )

    # 认证
    # HS256 建议密钥不短于 32 字节；生产务必通过环境变量覆盖
    secret_key: str = DEFAULT_SECRET_KEY
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    login_max_attempts: int = 5
    login_ip_max_attempts: int = 20
    login_window_seconds: int = 300
    trusted_proxy_ips: Annotated[list[str], NoDecode] = []

    # 文件存储：业务层只保存相对对象键，本地后端用于开发，后续可接对象存储适配器。
    storage_dir: Path = DEFAULT_STORAGE_DIR
    storage_backend: str = "local"
    max_upload_mb: int = 20

    # 资料库：只保留运行模式与模型缓存目录，其余处理策略固定在 core/library_policy.py。
    library_inline_processing: bool = True
    library_embedding_cache_dir: Path | None = None

    # 跨域
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:9527", "http://127.0.0.1:9527"]

    # 模型配置里保存的 API Key 用它加密；留空时从 SECRET_KEY 派生，轮换 SECRET_KEY 前请先迁移密钥。
    ai_config_encryption_key: str = ""
    ai_log_body_retention_days: int = Field(default=7, ge=1)
    # 运维档案的服务器/数据库密码使用独立用途密钥，避免与 AI 配置共用密文。
    ops_config_encryption_key: str = ""
    ops_recycle_retention_days: int = 30
    # provider_type=local 只允许访问这些主机名，避免把本地模型配置变成 SSRF 入口。
    local_ai_allowed_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1", "::1"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """拆分逗号分隔的 CORS 来源。"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("local_ai_allowed_hosts", mode="before")
    @classmethod
    def _split_hosts(cls, value: object) -> object:
        """拆分并规范化主机白名单。"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("trusted_proxy_ips", mode="before")
    @classmethod
    def _split_trusted_proxies(cls, value: object) -> object:
        """拆分可信代理网段配置。"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("initial_admin_password", mode="before")
    @classmethod
    def _empty_initial_admin_password(cls, value: object) -> object:
        """Compose 未配置初始密码时传入空字符串，按未设置处理。"""
        return None if value == "" else value

    @field_validator("trusted_proxy_ips")
    @classmethod
    def _validate_trusted_proxies(cls, value: list[str]) -> list[str]:
        """校验可信代理配置中的每个 CIDR。"""
        for item in value:
            try:
                ipaddress.ip_network(item, strict=False)
            except ValueError as exc:
                raise ValueError(f"非法的可信代理地址：{item}") from exc
        return value

    @field_validator("storage_dir", mode="before")
    @classmethod
    def _resolve_storage_dir(cls, value: object) -> Path:
        """把存储目录解析为绝对路径。"""
        if value in (None, ""):
            return DEFAULT_STORAGE_DIR
        return _project_path(value)

    @field_validator("library_embedding_cache_dir", mode="before")
    @classmethod
    def _resolve_cache_dir(cls, value: object) -> Path | None:
        """把缓存目录解析为绝对路径。"""
        if value in (None, ""):
            return None
        return _project_path(value)

    @model_validator(mode="after")
    def _validate_runtime_config(self) -> "Settings":
        """校验外部数据库连接和生产凭据。"""
        try:
            database = make_url(self.database_url)
        except (ArgumentError, ValueError) as exc:
            raise ValueError("DATABASE_URL 格式不正确") from exc
        if "@" in (database.host or ""):
            raise ValueError("DATABASE_URL 中的口令含未编码的 @，请先做 URL 编码")
        if database.drivername != "postgresql+psycopg" or not all(
            (database.username, database.host, database.database)
        ):
            raise ValueError("DATABASE_URL 必须使用 postgresql+psycopg 并包含用户名、主机和库名")
        if {"dbname", "database"} & database.query.keys():
            raise ValueError("DATABASE_URL 的查询参数不得覆盖数据库名")

        if self.environment != "production":
            return self

        if self.initial_admin_password is not None and (
            not 16 <= len(self.initial_admin_password.encode()) <= 72
            or self.initial_admin_password.strip() != self.initial_admin_password
        ):
            raise ValueError("TRACEHUB_INITIAL_ADMIN_PASSWORD 须为 16 至 72 字节，首尾不能有空白")

        secret = self.secret_key.strip()
        if (
            secret == DEFAULT_SECRET_KEY
            or len(secret) < MIN_PROD_SECRET_KEY_LENGTH
            or len(set(secret)) < 8
            or secret.lower() in WEAK_SECRET_KEYS
        ):
            raise ValueError("生产环境必须使用至少 32 位且足够随机的 SECRET_KEY")

        return self


def _project_path(value: object) -> Path:
    """相对路径统一按仓库根目录解析，避免随启动目录变化。"""
    path = Path(str(value)).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


@lru_cache
def get_settings() -> Settings:
    """获取进程级配置单例。"""
    return Settings()


settings = get_settings()
