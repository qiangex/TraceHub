"""AI 模型服务配置与调用记录查询。"""

from datetime import datetime
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from app.core.ai_security import decrypt_api_key, encrypt_api_key, validate_ai_base_url
from app.models import AiCallLog, AiProvider
from app.schemas.ai_provider import (
    CallLogOption,
    CallLogOptions,
    CallLogSummary,
    ProviderCreate,
    ProviderUpdate,
)
from app.services.ai.gateway import (
    AiRequestError,
    effective_timeout,
    list_provider_models,
    write_call_log,
)
from app.services.ai_setting_service import resolve_ai_settings


def list_providers(db: Session) -> list[AiProvider]:
    """按默认、备用、未分配角色的顺序返回配置。"""
    role_order = case(
        (AiProvider.role == "default", 0),
        (AiProvider.role == "fallback", 1),
        else_=2,
    )
    return list(
        db.execute(select(AiProvider).order_by(role_order, AiProvider.created_at, AiProvider.id)).scalars()
    )


def get_provider(db: Session, provider_id: int) -> AiProvider:
    provider = db.get(AiProvider, provider_id)
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型配置不存在")
    return provider


def create_provider(db: Session, payload: ProviderCreate) -> AiProvider:
    _ensure_name_available(db, payload.name)
    _ensure_base_url_safe(payload.base_url, payload.provider_type)
    provider = AiProvider(
        name=payload.name,
        provider_type=payload.provider_type,
        base_url=payload.base_url,
        api_key_encrypted=encrypt_api_key(payload.api_key) if payload.api_key else None,
        current_model=payload.current_model,
        available_models=[],
        timeout_seconds=payload.timeout_seconds,
        max_tokens=payload.max_tokens,
        is_active=payload.is_active,
    )
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


def update_provider(db: Session, provider: AiProvider, payload: ProviderUpdate) -> AiProvider:
    fields_set = payload.model_fields_set
    data = payload.model_dump(exclude_unset=True, exclude={"api_key", "clear_api_key"})
    if "name" in data and data["name"] is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="配置名称不能为空")
    if data.get("name"):
        _ensure_name_available(db, data["name"], exclude_id=provider.id)
    next_base_url = data.get("base_url", provider.base_url)
    next_provider_type = data.get("provider_type", provider.provider_type)
    _ensure_base_url_safe(next_base_url, next_provider_type)
    if (
        "base_url" in fields_set
        and next_base_url != provider.base_url
        and "api_key" not in fields_set
        and not payload.clear_api_key
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="修改模型地址时必须重新提供 API Key，或先清除旧 Key",
        )

    next_role = provider.role
    next_model = data.get("current_model", provider.current_model)
    next_active = data.get("is_active", provider.is_active)
    if next_role and (not next_model or not next_active):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="默认或备用模型必须保持启用并填写当前模型",
        )

    for field_name, value in data.items():
        setattr(provider, field_name, value)
    if payload.clear_api_key:
        provider.api_key_encrypted = None
    elif "api_key" in fields_set and payload.api_key:
        provider.api_key_encrypted = encrypt_api_key(payload.api_key)

    db.commit()
    db.refresh(provider)
    return provider


def delete_provider(db: Session, provider: AiProvider) -> None:
    db.delete(provider)
    db.commit()


def set_provider_role(db: Session, provider: AiProvider, role: str) -> AiProvider:
    """设置全局唯一的默认 / 备用模型。"""
    if role not in {"default", "fallback"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="角色只能是默认或备用")
    if not provider.is_active or not provider.current_model:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先启用配置并填写当前模型")
    if provider.role == role:
        return provider

    current = db.execute(select(AiProvider).where(AiProvider.role == role)).scalar_one_or_none()
    if current is not None:
        current.role = None
        db.flush()
    provider.role = role
    db.commit()
    db.refresh(provider)
    return provider


def refresh_provider_models(db: Session, provider: AiProvider, *, user_id: int | None = None) -> list[str]:
    """拉取并缓存服务端模型列表，同时记一条模型刷新审计。"""
    request_id = uuid4().hex
    api_key = _provider_api_key(provider)
    request_url = f"{provider.base_url.rstrip('/')}/models"
    runtime = resolve_ai_settings(db)
    try:
        _ensure_base_url_safe(provider.base_url, provider.provider_type)
        result = list_provider_models(
            provider.base_url,
            api_key,
            effective_timeout(provider.timeout_seconds, runtime.total_timeout_seconds),
            provider.provider_type,
        )
    except AiRequestError as exc:
        write_call_log(
            db,
            request_id=request_id,
            attempt=1,
            provider_id=provider.id,
            provider_name=provider.name,
            model=provider.current_model or "",
            usage_scene="provider.models",
            user_id=user_id,
            call_type="model_refresh",
            success=False,
            latency_ms=exc.latency_ms,
            fallback_used=False,
            request_url=request_url,
            request_method="GET",
            http_status=exc.http_status,
            upstream_request_id=exc.upstream_request_id,
            response_body=exc.response_body,
            error_type=exc.error_type,
            error_message=exc.message,
        )
        raise _http_error(exc) from exc

    write_call_log(
        db,
        request_id=request_id,
        attempt=1,
        provider_id=provider.id,
        provider_name=provider.name,
        model=provider.current_model or "",
        usage_scene="provider.models",
        user_id=user_id,
        call_type="model_refresh",
        success=True,
        latency_ms=result.latency_ms,
        fallback_used=False,
        request_url=result.request_url,
        request_method="GET",
        http_status=result.http_status,
        upstream_request_id=result.upstream_request_id,
        response_body=result.response_body,
    )
    provider.available_models = result.models
    if not provider.current_model and result.models:
        provider.current_model = result.models[0]
    db.commit()
    db.refresh(provider)
    return result.models


def list_call_logs(
    db: Session,
    *,
    start_at: datetime | None,
    end_at: datetime | None,
    provider_id: int | None,
    model: str | None,
    success: bool | None,
    call_type: str | None,
    scene: str | None,
    page: int,
    page_size: int,
) -> tuple[list[AiCallLog], int]:
    conditions = _log_conditions(start_at, end_at, provider_id, model, success, call_type, scene)
    rows = list(
        db.execute(
            select(AiCallLog)
            .where(*conditions)
            .order_by(AiCallLog.created_at.desc(), AiCallLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars()
    )
    total = db.execute(select(func.count(AiCallLog.id)).where(*conditions)).scalar_one()
    return rows, total


def get_call_log(db: Session, log_id: int) -> AiCallLog:
    """读取一条调用详情；正文只在详情接口返回，避免列表响应过大。"""
    log = db.get(AiCallLog, log_id)
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="调用记录不存在")
    return log


def summarize_call_logs(
    db: Session,
    *,
    start_at: datetime | None,
    end_at: datetime | None,
    provider_id: int | None,
    model: str | None,
    success: bool | None,
    call_type: str | None,
    scene: str | None,
) -> CallLogSummary:
    conditions = _log_conditions(start_at, end_at, provider_id, model, success, call_type, scene)
    calls, successes, input_tokens, output_tokens, total_tokens, avg_latency = db.execute(
        select(
            func.count(AiCallLog.id),
            func.coalesce(func.sum(case((AiCallLog.success.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(AiCallLog.input_tokens), 0),
            func.coalesce(func.sum(AiCallLog.output_tokens), 0),
            func.coalesce(func.sum(AiCallLog.total_tokens), 0),
            func.coalesce(func.avg(AiCallLog.latency_ms), 0),
        ).where(*conditions)
    ).one()
    fallback_switches = db.execute(
        select(func.count(distinct(AiCallLog.request_id))).where(
            *conditions,
            AiCallLog.attempt > 1,
        )
    ).scalar_one()
    calls = int(calls or 0)
    successes = int(successes or 0)
    return CallLogSummary(
        calls=calls,
        successes=successes,
        failures=max(calls - successes, 0),
        success_rate=round(successes / calls * 100, 1) if calls else 0,
        input_tokens=int(input_tokens or 0),
        output_tokens=int(output_tokens or 0),
        total_tokens=int(total_tokens or 0),
        avg_latency_ms=round(float(avg_latency or 0)),
        fallback_switches=int(fallback_switches or 0),
    )


def call_log_options(db: Session) -> CallLogOptions:
    provider_rows = db.execute(
        select(AiCallLog.provider_id, AiCallLog.provider_name)
        .where(AiCallLog.provider_id.is_not(None))
        .distinct()
        .order_by(AiCallLog.provider_name)
    ).all()
    models = list(
        db.execute(
            select(AiCallLog.requested_model)
            .where(AiCallLog.requested_model != "")
            .distinct()
            .order_by(AiCallLog.requested_model)
        ).scalars()
    )
    scenes = list(
        db.execute(select(AiCallLog.usage_scene).distinct().order_by(AiCallLog.usage_scene)).scalars()
    )
    return CallLogOptions(
        providers=[
            CallLogOption(value=int(provider_id), label=provider_name)
            for provider_id, provider_name in provider_rows
            if provider_id is not None
        ],
        models=models,
        scenes=scenes,
    )


def _log_conditions(
    start_at: datetime | None,
    end_at: datetime | None,
    provider_id: int | None,
    model: str | None,
    success: bool | None,
    call_type: str | None,
    scene: str | None,
) -> list:
    conditions = []
    if start_at is not None:
        conditions.append(AiCallLog.created_at >= start_at)
    if end_at is not None:
        conditions.append(AiCallLog.created_at <= end_at)
    if provider_id is not None:
        conditions.append(AiCallLog.provider_id == provider_id)
    if model:
        conditions.append(AiCallLog.requested_model == model.strip())
    if success is not None:
        conditions.append(AiCallLog.success.is_(success))
    if call_type:
        conditions.append(AiCallLog.call_type == call_type)
    if scene:
        conditions.append(AiCallLog.usage_scene == scene.strip())
    return conditions


def _ensure_name_available(db: Session, name: str, exclude_id: int | None = None) -> None:
    stmt = select(AiProvider.id).where(AiProvider.name == name)
    if exclude_id is not None:
        stmt = stmt.where(AiProvider.id != exclude_id)
    if db.execute(stmt.limit(1)).scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="配置名称已存在")


def _provider_api_key(provider: AiProvider) -> str | None:
    if not provider.api_key_encrypted:
        return None
    api_key = decrypt_api_key(provider.api_key_encrypted)
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="API Key 无法解密，请重新保存密钥",
        )
    return api_key


def _ensure_base_url_safe(base_url: str, provider_type: str) -> None:
    try:
        validate_ai_base_url(base_url, provider_type)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


def _http_error(exc: AiRequestError) -> HTTPException:
    status_code = status.HTTP_502_BAD_GATEWAY
    if exc.error_type == "auth":
        status_code = status.HTTP_400_BAD_REQUEST
    elif exc.error_type in {"invalid_request", "model_not_found"}:
        status_code = status.HTTP_400_BAD_REQUEST
    elif exc.error_type == "timeout":
        status_code = status.HTTP_504_GATEWAY_TIMEOUT
    return HTTPException(status_code=status_code, detail=f"模型服务调用失败：{exc.message}")
