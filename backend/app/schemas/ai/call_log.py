"""AI 调用审计接口模型。"""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AiCallType = Literal["business", "test", "model_refresh"]


class AiCallLogOut(BaseModel):
    """AI 调用日志出参。"""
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


class AiCallLogDetail(AiCallLogOut):
    """AI 调用日志详情出参。"""
    request_body: str | None = None
    response_body: str | None = None


class AiCallLogSummary(BaseModel):
    """AI 调用日志汇总。"""
    calls: int
    successes: int
    failures: int
    success_rate: float
    input_tokens: int
    output_tokens: int
    total_tokens: int
    avg_latency_ms: int
    fallback_switches: int


class AiCallLogOption(BaseModel):
    """AI 调用日志选项。"""
    value: int
    label: str


class AiCallLogOptions(BaseModel):
    """AI 调用日志选项集合。"""
    providers: list[AiCallLogOption] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    scenes: list[str] = Field(default_factory=list)
