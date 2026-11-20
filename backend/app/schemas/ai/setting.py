"""AI 调用设置接口模型。"""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UpdateValue


class AiSettingOut(BaseModel):
    """AI 调用设置出参。"""
    model_config = ConfigDict(from_attributes=True)

    total_timeout_seconds: float
    log_capture_bodies: bool
    log_body_max_chars: int


class AiSettingUpdate(BaseModel):
    """AI 调用设置更新入参。"""
    total_timeout_seconds: UpdateValue[float] = Field(default=None, ge=1, le=300)
    log_capture_bodies: UpdateValue[bool] = None
    log_body_max_chars: UpdateValue[int] = Field(default=None, ge=0, le=10_000_000)
