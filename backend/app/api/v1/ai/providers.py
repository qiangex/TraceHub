"""AI 模型配置接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi import status as http_status

from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_AI_PROVIDER_ADD,
    PERM_AI_PROVIDER_EDIT,
    PERM_AI_PROVIDER_REMOVE,
    PERM_AI_PROVIDER_TEST,
)
from app.db.base import utcnow
from app.models import User
from app.schemas.ai.provider import (
    AiProviderCreate,
    AiProviderModelsOut,
    AiProviderOut,
    AiProviderUpdate,
)
from app.services.ai import provider as ai_provider_service

router = APIRouter(prefix="/ai", tags=["AI"])


@router.get("/providers", response_model=list[AiProviderOut], summary="模型配置列表")
def list_providers(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_ai_models"))],
) -> list[AiProviderOut]:
    """模型配置列表。"""
    return [AiProviderOut.model_validate(provider) for provider in ai_provider_service.list_providers(db)]


@router.post(
    "/providers",
    response_model=AiProviderOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="新增模型配置",
)
def create_provider(
    payload: AiProviderCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_ADD, "sys_ai_models"))],
) -> AiProviderOut:
    """新增模型配置。"""
    return AiProviderOut.model_validate(ai_provider_service.create_provider(db, payload))


@router.patch("/providers/{provider_id}", response_model=AiProviderOut, summary="更新模型配置")
def update_provider(
    provider_id: int,
    payload: AiProviderUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_EDIT, "sys_ai_models"))],
) -> AiProviderOut:
    """更新模型配置。"""
    provider = ai_provider_service.get_provider(db, provider_id)
    return AiProviderOut.model_validate(ai_provider_service.update_provider(db, provider, payload))


@router.delete(
    "/providers/{provider_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="删除模型配置",
)
def delete_provider(
    provider_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_REMOVE, "sys_ai_models"))],
) -> None:
    """删除模型配置。"""
    ai_provider_service.delete_provider(db, ai_provider_service.get_provider(db, provider_id))


@router.get("/providers/{provider_id}/models", response_model=AiProviderModelsOut, summary="拉取模型列表")
def refresh_provider_models(
    provider_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_TEST, "sys_ai_models"))],
) -> AiProviderModelsOut:
    """拉取模型列表。"""
    provider = ai_provider_service.get_provider(db, provider_id)
    models = ai_provider_service.refresh_provider_models(db, provider, user_id=actor.id)
    return AiProviderModelsOut(
        provider_id=provider.id,
        models=models,
        current_model=provider.current_model,
        fetched_at=utcnow(),
    )


@router.post("/providers/{provider_id}/default", response_model=AiProviderOut, summary="设为默认模型")
def set_default_provider(
    provider_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_EDIT, "sys_ai_models"))],
) -> AiProviderOut:
    """设为默认模型。"""
    provider = ai_provider_service.get_provider(db, provider_id)
    return AiProviderOut.model_validate(ai_provider_service.set_provider_role(db, provider, "default"))


@router.post("/providers/{provider_id}/fallback", response_model=AiProviderOut, summary="设为备用模型")
def set_fallback_provider(
    provider_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_PROVIDER_EDIT, "sys_ai_models"))],
) -> AiProviderOut:
    """设为备用模型。"""
    provider = ai_provider_service.get_provider(db, provider_id)
    return AiProviderOut.model_validate(ai_provider_service.set_provider_role(db, provider, "fallback"))
