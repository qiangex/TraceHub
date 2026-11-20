"""AI 模型服务配置接口模型。"""

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UpdateValue

AiProviderType = Literal["external", "local"]
AiProviderRole = Literal["default", "fallback"]


class AiProviderCreate(BaseModel):
    """AI 模型配置创建入参。"""
    name: str = Field(min_length=1, max_length=128, description="配置名称")
    provider_type: AiProviderType = Field(default="external", description="外部或本地模型服务")
    base_url: str = Field(min_length=1, max_length=512, description="OpenAI 兼容接口基础地址")
    api_key: str | None = Field(default=None, max_length=4096, repr=False, description="访问密钥，可留空")
    current_model: str | None = Field(default=None, max_length=200, description="当前使用的模型")
    timeout_seconds: float = Field(default=60.0, ge=1, le=300, description="请求超时秒数")
    max_tokens: int = Field(default=2048, ge=1, le=32768, description="单次输出 token 上限")
    is_active: bool = Field(default=True, description="是否允许业务调用")

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        """必填名称去掉首尾空白后不能为空。"""
        normalized = value.strip()
        if not normalized:
            raise ValueError("配置名称不能为空")
        return normalized

    @field_validator("current_model")
    @classmethod
    def _strip_current_model(cls, value: str | None) -> str | None:
        """把空白可选文本规范为 None。"""
        return value.strip() or None if value is not None else None

    @field_validator("base_url")
    @classmethod
    def _normalize_base_url(cls, value: str) -> str:
        """去掉服务地址末尾斜杠。"""
        normalized = value.strip().rstrip("/")
        parsed = urlparse(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Base URL 必须是 http/https 地址")
        return normalized

    @field_validator("api_key")
    @classmethod
    def _clean_api_key(cls, value: str | None) -> str | None:
        """把空白密钥规范为 None。"""
        return value.strip() or None if value is not None else None


class AiProviderUpdate(BaseModel):
    """AI 模型配置更新入参。"""
    name: UpdateValue[str] = Field(default=None, min_length=1, max_length=128)
    provider_type: UpdateValue[AiProviderType] = None
    base_url: UpdateValue[str] = Field(default=None, min_length=1, max_length=512)
    api_key: str | None = Field(default=None, max_length=4096, repr=False)
    clear_api_key: bool = False
    current_model: str | None = Field(default=None, max_length=200)
    timeout_seconds: UpdateValue[float] = Field(default=None, ge=1, le=300)
    max_tokens: UpdateValue[int] = Field(default=None, ge=1, le=32768)
    is_active: UpdateValue[bool] = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str | None) -> str | None:
        """必填名称去掉首尾空白后不能为空。"""
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("配置名称不能为空")
        return normalized

    @field_validator("current_model")
    @classmethod
    def _strip_current_model(cls, value: str | None) -> str | None:
        """把空白可选文本规范为 None。"""
        return value.strip() or None if value is not None else None

    @field_validator("base_url")
    @classmethod
    def _normalize_base_url(cls, value: str | None) -> str | None:
        """去掉服务地址末尾斜杠。"""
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
        """把空白密钥规范为 None。"""
        return value.strip() or None if value is not None else None


class AiProviderOut(BaseModel):
    """AI 模型配置出参。"""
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


class AiProviderModelsOut(BaseModel):
    """AI 模型列表。"""
    provider_id: int
    models: list[str] = Field(default_factory=list)
    current_model: str | None = None
    fetched_at: datetime
