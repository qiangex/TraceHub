"""OpenAI 兼容模型的统一调用、降级与审计。"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ai_security import decrypt_api_key
from app.core.config import settings
from app.models import AiCallLog, AiProvider

logger = logging.getLogger(__name__)

# 一次尝试至少要留这么多秒：剩余预算不足时连接都建不起来，直接放弃更诚实。
MIN_ATTEMPT_SECONDS = 1.0


@dataclass(frozen=True)
class ChatResult:
    """一次成功模型响应的文本、用量与耗时。"""

    content: str
    model: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class AiRequestError(Exception):
    """把不同服务商的错误归一成页面可展示的类型。"""

    def __init__(self, message: str, *, error_type: str, latency_ms: int = 0):
        super().__init__(message)
        self.message = message
        self.error_type = error_type
        self.latency_ms = latency_ms


def _url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def _now() -> float:
    """单调时钟；抽成函数是为了让预算逻辑能被测试直接驱动。"""
    return time.monotonic()


def attempt_timeout(configured_seconds: float, remaining_seconds: float) -> float | None:
    """单次尝试的超时上限：不能超过整链预算剩余；剩余不足 1 秒时返回 None 表示跳过该候选。"""
    if remaining_seconds < MIN_ATTEMPT_SECONDS:
        return None
    return round(min(configured_seconds, remaining_seconds), 3)


def effective_timeout(configured_seconds: float) -> float:
    """把单个配置的超时收进整链预算。

    测试连接、拉模型列表这些单次调用也用同一个上限，
    保证任何一次模型 HTTP 请求都在 `AI_TOTAL_TIMEOUT_SECONDS` 内返回，
    不会拖到前端超时之后还在后台跑。
    """
    return max(min(configured_seconds, settings.ai_total_timeout_seconds), MIN_ATTEMPT_SECONDS)


def _headers(api_key: str | None) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _safe_message(value: object, api_key: str | None = None) -> str:
    """错误摘要只保留响应里的可读信息，不落完整响应或请求内容。"""
    message = str(value or "").strip() or "模型服务响应异常"
    if api_key:
        message = message.replace(api_key, "***")
    return message[:500]


def _response_error(response: httpx.Response, api_key: str | None, latency_ms: int) -> AiRequestError:
    detail = ""
    try:
        body = response.json()
        if isinstance(body, dict):
            error = body.get("error")
            if isinstance(error, dict):
                detail = str(error.get("message") or "")
            elif error:
                detail = str(error)
            detail = detail or str(body.get("detail") or body.get("message") or "")
    except ValueError:
        detail = response.text[:500]

    status_code = response.status_code
    error_type = "upstream_error"
    if status_code in {401, 403}:
        error_type = "auth"
    elif status_code == 404:
        error_type = "model_not_found"
    elif status_code == 429:
        error_type = "rate_limit"
    elif status_code in {400, 422}:
        error_type = "invalid_request"

    message = detail or response.reason_phrase or f"上游返回 HTTP {status_code}"
    return AiRequestError(
        _safe_message(f"HTTP {status_code}: {message}", api_key),
        error_type=error_type,
        latency_ms=latency_ms,
    )


def list_provider_models(
    base_url: str,
    api_key: str | None,
    timeout_seconds: float,
) -> tuple[list[str], int]:
    """调用 OpenAI 兼容的 /models 接口，返回排序后的模型 ID 和耗时。"""
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.get(_url(base_url, "models"), headers=_headers(api_key))
    except httpx.TimeoutException as exc:
        raise AiRequestError(
            "连接模型服务超时",
            error_type="timeout",
            latency_ms=round((time.perf_counter() - started) * 1000),
        ) from exc
    except httpx.RequestError as exc:
        raise AiRequestError(
            _safe_message(f"连接模型服务失败：{exc}", api_key),
            error_type="network",
            latency_ms=round((time.perf_counter() - started) * 1000),
        ) from exc

    latency_ms = round((time.perf_counter() - started) * 1000)
    if response.is_error:
        raise _response_error(response, api_key, latency_ms)
    try:
        payload = response.json()
    except ValueError as exc:
        raise AiRequestError(
            "模型服务返回的不是合法 JSON",
            error_type="invalid_response",
            latency_ms=latency_ms,
        ) from exc

    rows = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise AiRequestError(
            "模型服务响应结构异常，缺少模型列表",
            error_type="invalid_response",
            latency_ms=latency_ms,
        )

    models = {
        str(row.get("id") or row.get("name") or "").strip()
        for row in rows
        if isinstance(row, dict) and (row.get("id") or row.get("name"))
    }
    return sorted(models), latency_ms


def _content_text(message: object) -> str | None:
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            str(part.get("text") or "")
            for part in content
            if isinstance(part, dict) and part.get("type") in {None, "text"}
        ]
        text = "".join(parts)
        return text or None
    return None


def perform_chat(
    base_url: str,
    api_key: str | None,
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    timeout_seconds: float,
    max_tokens: int | None = None,
) -> ChatResult:
    """直接调用一个 OpenAI 兼容的 /chat/completions 服务。"""
    started = time.perf_counter()
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.post(
                _url(base_url, "chat/completions"),
                json=payload,
                headers=_headers(api_key),
            )
    except httpx.TimeoutException as exc:
        raise AiRequestError(
            "调用模型服务超时",
            error_type="timeout",
            latency_ms=round((time.perf_counter() - started) * 1000),
        ) from exc
    except httpx.RequestError as exc:
        raise AiRequestError(
            _safe_message(f"连接模型服务失败：{exc}", api_key),
            error_type="network",
            latency_ms=round((time.perf_counter() - started) * 1000),
        ) from exc

    latency_ms = round((time.perf_counter() - started) * 1000)
    if response.is_error:
        raise _response_error(response, api_key, latency_ms)
    try:
        data = response.json()
        content = _content_text(data["choices"][0]["message"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise AiRequestError(
            "模型服务响应结构异常，缺少回复内容",
            error_type="invalid_response",
            latency_ms=latency_ms,
        ) from exc
    if not content:
        raise AiRequestError(
            "模型返回了空回复",
            error_type="invalid_response",
            latency_ms=latency_ms,
        )

    usage = data.get("usage") if isinstance(data, dict) else {}
    usage = usage if isinstance(usage, dict) else {}
    input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    total_tokens = int(usage.get("total_tokens") or input_tokens + output_tokens)
    return ChatResult(
        content=content,
        model=str(data.get("model") or model),
        latency_ms=latency_ms,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )


def write_call_log(
    db: Session | None,
    *,
    request_id: str,
    attempt: int,
    provider_id: int | None,
    provider_name: str,
    model: str,
    usage_scene: str,
    user_id: int | None,
    call_type: str,
    success: bool,
    latency_ms: int,
    fallback_used: bool,
    input_tokens: int = 0,
    output_tokens: int = 0,
    total_tokens: int = 0,
    error_type: str | None = None,
    error_message: str | None = None,
) -> None:
    """用同库独立会话落日志，避免一次只读业务请求因日志而漏记。"""
    if db is None:
        return
    record = AiCallLog(
        request_id=request_id,
        attempt=attempt,
        user_id=user_id,
        usage_scene=usage_scene[:64],
        provider_id=provider_id,
        provider_name=provider_name[:128],
        model=model[:200],
        call_type=call_type,
        success=success,
        latency_ms=max(latency_ms, 0),
        input_tokens=max(input_tokens, 0),
        output_tokens=max(output_tokens, 0),
        total_tokens=max(total_tokens, 0),
        fallback_used=fallback_used,
        error_type=error_type,
        error_message=_safe_message(error_message)[:500] if error_message else None,
    )
    try:
        with Session(bind=db.get_bind(), expire_on_commit=False) as log_db:
            log_db.add(record)
            log_db.commit()
    except Exception:
        logger.exception("写入 AI 调用日志失败")


@dataclass(frozen=True)
class _ProviderCandidate:
    provider_id: int | None
    name: str
    base_url: str
    api_key: str | None
    model: str
    timeout_seconds: float
    max_tokens: int | None = None
    config_error: str | None = None

def _candidate_from_provider(provider: AiProvider) -> _ProviderCandidate:
    api_key = decrypt_api_key(provider.api_key_encrypted) if provider.api_key_encrypted else None
    config_error = None
    if provider.api_key_encrypted and api_key is None:
        config_error = "API Key 无法解密，请重新保存密钥"
    return _ProviderCandidate(
        provider_id=provider.id,
        name=provider.name,
        base_url=provider.base_url,
        api_key=api_key,
        model=provider.current_model or "",
        timeout_seconds=provider.timeout_seconds,
        max_tokens=settings.ai_max_tokens,
        config_error=config_error,
    )


def _environment_candidate() -> _ProviderCandidate | None:
    if not settings.ai_enabled:
        return None
    return _ProviderCandidate(
        provider_id=None,
        name=f"环境变量（{settings.ai_provider}）",
        base_url=settings.ai_base_url,
        api_key=settings.ai_api_key,
        model=settings.ai_model,
        timeout_seconds=settings.ai_timeout_seconds,
        max_tokens=settings.ai_max_tokens,
    )



def _role_provider(db: Session, role: str) -> AiProvider | None:
    return db.execute(
        select(AiProvider).where(
            AiProvider.role == role,
            AiProvider.is_active.is_(True),
            AiProvider.current_model.is_not(None),
            AiProvider.current_model != "",
        )
    ).scalar_one_or_none()


def has_available_model(db: Session | None = None) -> bool:
    """判断数据库配置或环境变量是否至少有一个可调用模型。"""
    if db is not None:
        configured = db.execute(
            select(AiProvider.id)
            .where(
                AiProvider.role.in_(("default", "fallback")),
                AiProvider.is_active.is_(True),
                AiProvider.current_model.is_not(None),
                AiProvider.current_model != "",
            )
            .limit(1)
        ).scalar_one_or_none()
        if configured is not None:
            return True
    return settings.ai_enabled


def gateway_chat(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    *,
    db: Session | None = None,
    scene: str = "general",
    user_id: int | None = None,
    call_type: str = "business",
    response_parser: Callable[[str], Any] | None = None,
) -> Any | None:
    """按默认 → 备用 → 环境变量调用；每次尝试都写一条审计记录。"""
    candidates: list[_ProviderCandidate] = []
    if db is not None:
        for role in ("default", "fallback"):
            provider = _role_provider(db, role)
            if provider is not None:
                candidates.append(_candidate_from_provider(provider))
    environment = _environment_candidate()
    if environment is not None:
        candidates.append(environment)
    if not candidates:
        return None

    request_id = uuid4().hex
    # 整条降级链共享一份时间预算：单次超时再长也不会超预算，预算用完就停止降级，
    # 这样后端不会在前端已经超时之后还在后台继续调模型。
    deadline = _now() + settings.ai_total_timeout_seconds
    for attempt, candidate in enumerate(candidates, start=1):
        fallback_used = attempt > 1
        if candidate.config_error:
            write_call_log(
                db,
                request_id=request_id,
                attempt=attempt,
                provider_id=candidate.provider_id,
                provider_name=candidate.name,
                model=candidate.model,
                usage_scene=scene,
                user_id=user_id,
                call_type=call_type,
                success=False,
                latency_ms=0,
                fallback_used=fallback_used,
                error_type="configuration",
                error_message=candidate.config_error,
            )
            continue

        timeout_seconds = attempt_timeout(candidate.timeout_seconds, deadline - _now())
        if timeout_seconds is None:
            write_call_log(
                db,
                request_id=request_id,
                attempt=attempt,
                provider_id=candidate.provider_id,
                provider_name=candidate.name,
                model=candidate.model,
                usage_scene=scene,
                user_id=user_id,
                call_type=call_type,
                success=False,
                latency_ms=0,
                fallback_used=fallback_used,
                error_type="timeout",
                error_message=f"模型调用总预算（{settings.ai_total_timeout_seconds:g}s）已用完，未再尝试该候选",
            )
            break

        try:
            result = perform_chat(
                candidate.base_url,
                candidate.api_key,
                candidate.model,
                messages,
                temperature=temperature,
                timeout_seconds=timeout_seconds,
                max_tokens=candidate.max_tokens,
            )
            parsed = response_parser(result.content) if response_parser else result.content
        except AiRequestError as exc:
            write_call_log(
                db,
                request_id=request_id,
                attempt=attempt,
                provider_id=candidate.provider_id,
                provider_name=candidate.name,
                model=candidate.model,
                usage_scene=scene,
                user_id=user_id,
                call_type=call_type,
                success=False,
                latency_ms=exc.latency_ms,
                fallback_used=fallback_used,
                error_type=exc.error_type,
                error_message=exc.message,
            )
            logger.warning("模型调用失败 [%s] %s", exc.error_type, exc.message)
            continue
        except ValueError as exc:
            write_call_log(
                db,
                request_id=request_id,
                attempt=attempt,
                provider_id=candidate.provider_id,
                provider_name=candidate.name,
                model=candidate.model,
                usage_scene=scene,
                user_id=user_id,
                call_type=call_type,
                success=False,
                latency_ms=0,
                fallback_used=fallback_used,
                error_type="invalid_response",
                error_message=str(exc),
            )
            continue

        write_call_log(
            db,
            request_id=request_id,
            attempt=attempt,
            provider_id=candidate.provider_id,
            provider_name=candidate.name,
            model=result.model,
            usage_scene=scene,
            user_id=user_id,
            call_type=call_type,
            success=True,
            latency_ms=result.latency_ms,
            fallback_used=fallback_used,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            total_tokens=result.total_tokens,
        )
        return parsed
    return None
