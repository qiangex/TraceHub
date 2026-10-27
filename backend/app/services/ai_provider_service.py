"""AI 模型服务配置、连通性测试与调用记录查询。"""

from datetime import datetime
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from app.core.ai_security import decrypt_api_key, encrypt_api_key
from app.db.base import utcnow
from app.models import AiCallLog, AiProvider
from app.schemas.ai_provider import (
    CallLogOption,
    CallLogOptions,
    CallLogSummary,
    ProviderCreate,
    ProviderTestChatRequest,
    ProviderTestOut,
    ProviderUpdate,
)
from app.services.ai.gateway import (
    AiRequestError,
    effective_timeout,
    list_provider_models,
    perform_chat,
    write_call_log,
)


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
    provider = AiProvider(
        name=payload.name,
        provider_type=payload.provider_type,
        base_url=payload.base_url,
        api_key_encrypted=encrypt_api_key(payload.api_key) if payload.api_key else None,
        current_model=payload.current_model,
        available_models=[],
        timeout_seconds=payload.timeout_seconds,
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
    try:
        models, latency_ms = list_provider_models(
            provider.base_url,
            api_key,
            effective_timeout(provider.timeout_seconds),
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
        latency_ms=latency_ms,
        fallback_used=False,
    )
    provider.available_models = models
    if not provider.current_model and models:
        provider.current_model = models[0]
    db.commit()
    db.refresh(provider)
    return models


def test_connection(db: Session, provider: AiProvider, *, user_id: int | None = None) -> ProviderTestOut:
    """通过模型列表接口验证地址、密钥和响应结构。"""
    request_id = uuid4().hex
    started = utcnow()
    api_key = _provider_api_key(provider)
    try:
        models, latency_ms = list_provider_models(
            provider.base_url,
            api_key,
            effective_timeout(provider.timeout_seconds),
        )
    except AiRequestError as exc:
        message = _http_error(exc).detail
        _mark_test_failed(db, provider, exc.latency_ms, message)
        write_call_log(
            db,
            request_id=request_id,
            attempt=1,
            provider_id=provider.id,
            provider_name=provider.name,
            model=provider.current_model or "",
            usage_scene="provider.test_connection",
            user_id=user_id,
            call_type="test",
            success=False,
            latency_ms=exc.latency_ms,
            fallback_used=False,
            error_type=exc.error_type,
            error_message=exc.message,
        )
        raise _http_error(exc) from exc

    provider.available_models = models
    if not provider.current_model and models:
        provider.current_model = models[0]
    provider.last_test_at = utcnow()
    provider.last_test_ok = True
    provider.last_test_latency_ms = latency_ms
    provider.last_test_message = f"连接成功，发现 {len(models)} 个模型"
    db.commit()
    db.refresh(provider)
    write_call_log(
        db,
        request_id=request_id,
        attempt=1,
        provider_id=provider.id,
        provider_name=provider.name,
        model=provider.current_model or "",
        usage_scene="provider.test_connection",
        user_id=user_id,
        call_type="test",
        success=True,
        latency_ms=latency_ms,
        fallback_used=False,
    )
    return ProviderTestOut(
        success=True,
        message=provider.last_test_message,
        model=provider.current_model or "",
        latency_ms=latency_ms,
        tested_at=started,
    )


def test_chat(
    db: Session,
    provider: AiProvider,
    payload: ProviderTestChatRequest,
    *,
    user_id: int | None = None,
) -> ProviderTestOut:
    """向当前配置发送一条短对话，验证完整生成链路。"""
    model = (payload.model or provider.current_model or "").strip()
    if not model:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先选择或填写模型")
    api_key = _provider_api_key(provider)
    request_id = uuid4().hex
    tested_at = utcnow()
    try:
        result = perform_chat(
            provider.base_url,
            api_key,
            model,
            [{"role": "user", "content": payload.prompt}],
            temperature=0,
            timeout_seconds=effective_timeout(provider.timeout_seconds),
        )
    except AiRequestError as exc:
        message = _http_error(exc).detail
        _mark_test_failed(db, provider, exc.latency_ms, message)
        write_call_log(
            db,
            request_id=request_id,
            attempt=1,
            provider_id=provider.id,
            provider_name=provider.name,
            model=model,
            usage_scene="provider.test_chat",
            user_id=user_id,
            call_type="test",
            success=False,
            latency_ms=exc.latency_ms,
            fallback_used=False,
            error_type=exc.error_type,
            error_message=exc.message,
        )
        raise _http_error(exc) from exc

    provider.last_test_at = utcnow()
    provider.last_test_ok = True
    provider.last_test_latency_ms = result.latency_ms
    provider.last_test_message = "测试对话成功"
    db.commit()
    db.refresh(provider)
    write_call_log(
        db,
        request_id=request_id,
        attempt=1,
        provider_id=provider.id,
        provider_name=provider.name,
        model=result.model,
        usage_scene="provider.test_chat",
        user_id=user_id,
        call_type="test",
        success=True,
        latency_ms=result.latency_ms,
        fallback_used=False,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
    )
    return ProviderTestOut(
        success=True,
        message="测试对话成功",
        model=result.model,
        latency_ms=result.latency_ms,
        reply=result.content[:2000],
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
        tested_at=tested_at,
    )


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
            select(AiCallLog.model)
            .where(AiCallLog.model != "")
            .distinct()
            .order_by(AiCallLog.model)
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
        conditions.append(AiCallLog.model == model.strip())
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


def _mark_test_failed(db: Session, provider: AiProvider, latency_ms: int, message: str) -> None:
    provider.last_test_at = utcnow()
    provider.last_test_ok = False
    provider.last_test_latency_ms = latency_ms
    provider.last_test_message = message[:500]
    db.commit()
    db.refresh(provider)


def _http_error(exc: AiRequestError) -> HTTPException:
    status_code = status.HTTP_502_BAD_GATEWAY
    if exc.error_type == "auth":
        status_code = status.HTTP_400_BAD_REQUEST
    elif exc.error_type in {"invalid_request", "model_not_found"}:
        status_code = status.HTTP_400_BAD_REQUEST
    elif exc.error_type == "timeout":
        status_code = status.HTTP_504_GATEWAY_TIMEOUT
    return HTTPException(status_code=status_code, detail=f"模型服务调用失败：{exc.message}")
