"""AI 模型服务配置与调用审计结构。"""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProviderType = Literal["external", "local", "magpie"]
ProviderRole = Literal["default", "fallback"]
CallType = Literal["business", "test", "model_refresh"]


class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128, description="配置名称")
    provider_type: ProviderType = Field(default="external", description="外部、本地或 Magpie")
    base_url: str = Field(min_length=1, max_length=512, description="OpenAI 兼容接口基础地址")
    api_key: str | None = Field(default=None, max_length=4096, repr=False, description="访问密钥，可留空")
    current_model: str | None = Field(default=None, max_length=200, description="当前使用的模型")
    timeout_seconds: float = Field(default=60.0, ge=1, le=300, description="请求超时秒数")
    max_tokens: int = Field(default=2048, ge=1, le=32768, description="单次输出 token 上限")
    is_active: bool = Field(default=True, description="是否允许业务调用")

    @field_validator("name", "current_model")
    @classmethod
    def _strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("base_url")
    @classmethod
    def _normalize_base_url(cls, value: str) -> str:
        normalized = value.strip().rstrip("/")
        parsed = urlparse(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Base URL 必须是 http/https 地址")
        return normalized

    @field_validator("api_key")
    @classmethod
    def _clean_api_key(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ProviderUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    provider_type: ProviderType | None = None
    base_url: str | None = Field(default=None, min_length=1, max_length=512)
    api_key: str | None = Field(default=None, max_length=4096, repr=False)
    clear_api_key: bool = False
    current_model: str | None = Field(default=None, max_length=200)
    timeout_seconds: float | None = Field(default=None, ge=1, le=300)
    max_tokens: int | None = Field(default=None, ge=1, le=32768)
    is_active: bool | None = None

    @field_validator("name", "current_model")
    @classmethod
    def _strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("base_url")
    @classmethod
    def _normalize_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().rstrip("/")
        parsed = urlparse(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Base URL 必须是 http/https 地址")
        return normalized

    @field_validator("api_key")
    @classmethod
    def _clean_api_key(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    provider_type: str
    base_url: str
    has_api_key: bool
    api_key_masked: str | None = None
    current_model: str | None = None
    available_models: list[str] = Field(default_factory=list)
    role: str | None = None
    timeout_seconds: float
    max_tokens: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AiSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_timeout_seconds: float
    log_capture_bodies: bool
    log_body_max_chars: int


class AiSettingUpdate(BaseModel):
    total_timeout_seconds: float | None = Field(default=None, ge=1, le=300)
    log_capture_bodies: bool | None = None
    log_body_max_chars: int | None = Field(default=None, ge=0, le=10_000_000)


class ProviderModelsOut(BaseModel):
    provider_id: int
    models: list[str] = Field(default_factory=list)
    current_model: str | None = None
    fetched_at: datetime


class CallLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: str
    attempt: int
    user_id: int | None = None
    user_name: str | None = None
    usage_scene: str
    provider_id: int | None = None
    provider_name: str
    requested_model: str | None = None
    model: str
    request_url: str | None = None
    request_method: str | None = None
    http_status: int | None = None
    upstream_request_id: str | None = None
    is_stream: bool = False
    finish_reason: str | None = None
    cost_amount: Decimal | None = None
    cost_currency: str | None = None
    call_type: str
    success: bool
    latency_ms: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    fallback_used: bool
    error_type: str | None = None
    error_message: str | None = None
    created_at: datetime


class CallLogDetail(CallLogOut):
    request_body: str | None = None
    response_body: str | None = None


class CallLogSummary(BaseModel):
    calls: int
    successes: int
    failures: int
    success_rate: float
    input_tokens: int
    output_tokens: int
    total_tokens: int
    avg_latency_ms: int
    fallback_switches: int


class CallLogOption(BaseModel):
    value: int
    label: str


class CallLogOptions(BaseModel):
    providers: list[CallLogOption] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    scenes: list[str] = Field(default_factory=list)
