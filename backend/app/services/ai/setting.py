"""AI 全局调用策略的读取与更新。"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import AiSetting
from app.schemas.ai.setting import AiSettingUpdate

AI_SETTING_ID = 1
DEFAULT_TOTAL_TIMEOUT_SECONDS = 25.0
DEFAULT_LOG_CAPTURE_BODIES = False
DEFAULT_LOG_BODY_MAX_CHARS = 100_000


@dataclass(frozen=True)
class AiRuntimeSettings:
    """一次请求使用的 AI 运行时设置。"""
    total_timeout_seconds: float = DEFAULT_TOTAL_TIMEOUT_SECONDS
    log_capture_bodies: bool = DEFAULT_LOG_CAPTURE_BODIES
    log_body_max_chars: int = DEFAULT_LOG_BODY_MAX_CHARS


def resolve_ai_settings(db: Session | None) -> AiRuntimeSettings:
    """读取单行配置；迁移尚未写入或测试库为空时使用代码默认值。"""
    if db is None:
        return AiRuntimeSettings()
    row = db.get(AiSetting, AI_SETTING_ID)
    if row is None:
        return AiRuntimeSettings()
    return AiRuntimeSettings(
        total_timeout_seconds=row.total_timeout_seconds,
        log_capture_bodies=row.log_capture_bodies,
        log_body_max_chars=row.log_body_max_chars,
    )


def update_ai_settings(db: Session, payload: AiSettingUpdate) -> AiSetting:
    """更新 AI 调用设置。"""
    row = db.get(AiSetting, AI_SETTING_ID)
    if row is None:
        row = AiSetting(
            id=AI_SETTING_ID,
            total_timeout_seconds=DEFAULT_TOTAL_TIMEOUT_SECONDS,
            log_capture_bodies=DEFAULT_LOG_CAPTURE_BODIES,
            log_body_max_chars=DEFAULT_LOG_BODY_MAX_CHARS,
        )
        db.add(row)

    for field_name, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(row, field_name, value)
    db.commit()
    db.refresh(row)
    return row
