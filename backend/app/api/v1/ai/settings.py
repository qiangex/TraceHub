"""AI 调用设置接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_AI_PROVIDER_EDIT
from app.models import User
from app.schemas.ai.setting import AiSettingOut, AiSettingUpdate
from app.services.ai import setting as ai_setting_service

router = APIRouter(prefix="/ai", tags=["AI"])


@router.get("/settings", response_model=AiSettingOut, summary="AI 调用设置")
def get_ai_settings(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_ai_models"))],
) -> AiSettingOut:
    """AI 调用设置。"""
    return AiSettingOut.model_validate(ai_setting_service.resolve_ai_settings(db))


@router.patch("/settings", response_model=AiSettingOut, summary="更新 AI 调用设置")
def update_ai_settings(
    payload: AiSettingUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_EDIT, "sys_ai_models"))],
) -> AiSettingOut:
    """更新 AI 调用设置。"""
    return AiSettingOut.model_validate(ai_setting_service.update_ai_settings(db, payload))
