"""应用配置。所有配置项均可通过环境变量或 .env 覆盖。"""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STORAGE_DIR = PROJECT_ROOT / "data" / "uploads"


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
    storage_dir: Path = DEFAULT_STORAGE_DIR
    max_upload_mb: int = 20

    # 资料库：转换、OCR、版本识别和检索都在独立 Worker 中完成。
    library_inline_processing: bool = True
    library_supported_extensions: list[str] = [
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".txt",
        ".md",
        ".markdown",
        ".pdf",
    ]
    library_preview_text_limit: int = 500_000
    library_sheet_preview_rows: int = 200
    library_auto_merge_score: float = 0.88
    library_auto_merge_content_score: float = 0.80
    library_confirm_merge_score: float = 0.72
    library_confirm_near_score: float = 0.60
    library_confirm_name_score: float = 0.90
    library_match_scan_limit: int = 200
    library_match_detail_limit: int = 60
    library_match_semantic_limit: int = 40
    library_embedding_enabled: bool = True
    library_embedding_model: str = "BAAI/bge-small-zh-v1.5"
    library_embedding_dimensions: int = 512
    library_embedding_cache_dir: Path | None = None
    library_embedding_threads: int = 2
    # 语义召回只接受达到相关度下限的结果；“最近的向量”不等于“命中的证据”。
    library_search_semantic_min_score: float = 0.55
    library_semantic_candidate_limit: int = 20
    library_worker_poll_seconds: float = 2.0
    library_worker_lease_seconds: int = 600
    library_worker_heartbeat_seconds: int = 30
    library_soffice_binary: str = "soffice"
    library_ocr_engine: str = "tesseract"
    library_ocr_binary: str = "ocrmypdf"
    library_tesseract_binary: str = "tesseract"
    library_ocr_languages: str = "chi_sim+eng"
    library_conversion_timeout_seconds: int = 120
    library_ocr_timeout_seconds: int = 300
    library_image_ocr_enabled: bool = True
    library_image_ocr_timeout_seconds: int = 60

    # 跨域
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # AI 接入
    ai_provider: str = "none"  # none | openai
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 60.0
    # 一次业务调用（含默认→备用→环境变量的整条降级链）允许花掉的总时间。
    # 它比单个模型配置的 ai_timeout_seconds 更严格：无论模型配了多长超时，
    # 后端都会在总预算内返回，不会拖到前端请求超时之后还在后台继续调模型。
    ai_total_timeout_seconds: float = 25.0
    # 单次对话的最大输出 token。设上限是防止生成长文（周报 / 总结）时把同步接口一直挂住，
    # 也避免模型无限输出拖垮超时；留空交给服务端默认。
    ai_max_tokens: int | None = 2048
    # 调用详情会保存 Prompt 与上游响应，便于像 new-api 一样排查；敏感环境可通过环境变量关闭。
    ai_log_capture_bodies: bool = True
    ai_log_body_max_chars: int = 100_000
    # 模型配置里保存的 API Key 用它加密；留空时从 SECRET_KEY 派生，轮换 SECRET_KEY 前请先迁移密钥。
    ai_config_encryption_key: str = ""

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

    # 摘要外送：配置了 URL 才会推送；不配置时周报仍只在本地生成。
    digest_webhook_url: str = ""
    digest_webhook_token: str = ""
    digest_webhook_timeout_seconds: float = 10.0
    digest_webhook_format: str = "markdown"  # markdown | json
    digest_default_days: int = 7

    # SVN 手动拉取：密码加密保存，异步任务通过官方 svn 客户端读取。
    svn_password_encryption_key: str = ""
    svn_binary: str = "svn"
    svn_timeout_seconds: float = 20.0
    svn_sync_batch_size: int = 10
    svn_collect_diff: bool = True
    svn_diff_max_paths: int = 1000
    svn_diff_view_max_chars: int = 500_000
    svn_diff_view_max_lines: int = 6000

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
