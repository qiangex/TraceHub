"""OpenAI 兼容模型的统一调用、降级与审计。"""

import json
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.ai_security import decrypt_api_key, pin_ai_request_url, validate_ai_base_url
from app.models import AiCallLog, AiProvider
from app.services.ai.setting import AiRuntimeSettings, resolve_ai_settings

logger = logging.getLogger(__name__)

# 一次尝试至少要留这么多秒：剩余预算不足时连接都建不起来，直接放弃更诚实。
MIN_ATTEMPT_SECONDS = 1.0
MAX_RATE_LIMIT_RETRIES = 3


@dataclass
class _ProviderSlot:
    """同一模型串行执行，并记录上次请求时间供限流间隔使用。"""

    lock: threading.Lock = field(default_factory=threading.Lock)
    last_started_at: float = 0.0


_slots_guard = threading.Lock()
_provider_slots: dict[str, _ProviderSlot] = {}


@dataclass(frozen=True)
class ChatResult:
    """一次成功模型响应的文本、用量与耗时。"""

    content: str
    model: str
    latency_ms: int
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    finish_reason: str | None = None
    response_body: str | None = None
    http_status: int | None = None
    upstream_request_id: str | None = None
    cost_amount: Decimal | None = None
    cost_currency: str | None = None


@dataclass(frozen=True)
class ModelListResult:
    """一次模型列表请求的结果与审计信息。"""

    models: list[str]
    latency_ms: int
    request_url: str
    response_body: str | None = None
    http_status: int | None = None
    upstream_request_id: str | None = None


class AiRequestError(Exception):
    """把不同服务商的错误归一成页面可展示的类型。"""

    def __init__(
        self,
        message: str,
        *,
        error_type: str,
        latency_ms: int = 0,
        http_status: int | None = None,
        response_body: str | None = None,
        upstream_request_id: str | None = None,
        retry_after_seconds: float | None = None,
    ):
        """初始化 AiRequestError。"""
        super().__init__(message)
        self.message = message
        self.error_type = error_type
        self.latency_ms = latency_ms
        self.http_status = http_status
        self.response_body = response_body
        self.upstream_request_id = upstream_request_id
        self.retry_after_seconds = retry_after_seconds


def _url(base_url: str, path: str) -> str:
    """拼接服务地址与接口路径。"""
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def _now() -> float:
    """单调时钟；抽成函数是为了让预算逻辑能被测试直接驱动。"""
    return time.monotonic()


def _sleep(seconds: float) -> None:
    """抽成函数便于测试限流退避，不真的等待。"""
    time.sleep(max(seconds, 0))


def _provider_slot(candidate: "_ProviderCandidate") -> _ProviderSlot:
    """取得同一模型的串行槽位。"""
    provider_key = candidate.provider_id if candidate.provider_id is not None else candidate.base_url
    key = f"{provider_key}:{candidate.model}"
    with _slots_guard:
        return _provider_slots.setdefault(key, _ProviderSlot())


def _wait_for_provider_turn(slot: _ProviderSlot, min_interval_seconds: float) -> float:
    """在持锁状态下等到安全间隔，返回真正等待的秒数。"""
    if min_interval_seconds <= 0:
        # 即使当前调用不要求间隔，也要让后续文档请求知道这个模型刚刚被用过。
        slot.last_started_at = time.monotonic()
        return 0.0
    now = _now()
    wait_seconds = max(0.0, min_interval_seconds - (now - slot.last_started_at))
    if wait_seconds > 0:
        _sleep(wait_seconds)
    slot.last_started_at = _now()
    return wait_seconds


def _retry_after_seconds(response: httpx.Response) -> float | None:
    """从响应头解析重试等待秒数。"""
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        seconds = float(raw.strip())
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=UTC)
        seconds = (retry_at - datetime.now(UTC)).total_seconds()
    return min(max(seconds, 0.0), 60.0)


def attempt_timeout(configured_seconds: float, remaining_seconds: float) -> float | None:
    """单次尝试的超时上限：不能超过整链预算剩余；剩余不足 1 秒时返回 None 表示跳过该候选。"""
    if remaining_seconds < MIN_ATTEMPT_SECONDS:
        return None
    return round(min(configured_seconds, remaining_seconds), 3)


def effective_timeout(configured_seconds: float, total_timeout_seconds: float) -> float:
    """把单个配置的超时收进整链预算。

    测试连接、拉模型列表这些单次调用也用同一个上限，
    保证任何一次模型 HTTP 请求都在调用设置的总预算内返回，
    不会拖到前端超时之后还在后台跑。
    """
    return max(min(configured_seconds, total_timeout_seconds), MIN_ATTEMPT_SECONDS)


def _headers(api_key: str | None) -> dict[str, str]:
    """构造上游请求头并隐藏空密钥。"""
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _pinned_request(url: str, provider_type: str) -> tuple[str, dict[str, str], dict[str, str]]:
    """解析并固定目标 IP；Host 与 SNI 仍使用原域名，证书校验也按原域名进行。"""
    try:
        target = pin_ai_request_url(url, provider_type)
    except ValueError as exc:
        raise AiRequestError(str(exc), error_type="configuration") from exc
    headers = {"Host": target.host_header}
    extensions = {"sni_hostname": target.sni_hostname} if target.sni_hostname else {}
    return target.url, headers, extensions


def _safe_message(value: object, api_key: str | None = None) -> str:
    """错误摘要只保留响应里的可读信息，不落完整响应或请求内容。"""
    message = str(value or "").strip() or "模型服务响应异常"
    if api_key:
        message = message.replace(api_key, "***")
    return message[:500]


def _json_text(value: object) -> str:
    """把结构化内容压成稳定 JSON，详情页再按需格式化展示。"""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _capture_body(value: object | None, runtime: AiRuntimeSettings) -> str | None:
    """统一截断请求与响应正文，避免单条审计日志无限增长。"""
    if value is None or not runtime.log_capture_bodies:
        return None

    text = value if isinstance(value, str) else _json_text(value)
    limit = max(runtime.log_body_max_chars, 0)
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n\n[内容已截断，原始长度 {len(text)} 字符]"


def _upstream_request_id(response: httpx.Response, payload: object | None = None) -> str | None:
    """优先取上游请求头；没有时回退到响应 JSON 里的 id/request_id。"""
    for header in ("x-request-id", "request-id", "openai-request-id"):
        value = response.headers.get(header)
        if value:
            return value[:128]
    if isinstance(payload, dict):
        for key in ("id", "request_id"):
            value = payload.get(key)
            if value:
                return str(value)[:128]
    return None


def _chat_payload(
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int | None,
) -> dict[str, Any]:
    """构造 OpenAI 兼容聊天请求体。"""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens
    return payload


def _usage_cost(usage: dict) -> tuple[Decimal | None, str | None]:
    """只采纳上游明确返回的费用，不在本地按价格表推算。"""
    raw_amount = usage.get("cost")
    if raw_amount is None:
        raw_amount = usage.get("total_cost")
    if raw_amount is None:
        return None, None
    try:
        amount = Decimal(str(raw_amount)).quantize(Decimal("0.00000001"))
    except InvalidOperation:
        return None, None
    raw_currency = usage.get("cost_currency") or usage.get("currency")
    currency = str(raw_currency).strip()[:8] if raw_currency else None
    return amount, currency


def _response_error(
    response: httpx.Response,
    api_key: str | None,
    latency_ms: int,
    payload: object | None = None,
) -> AiRequestError:
    """从上游响应中提取可读错误。"""
    detail = ""
    body_text = response.text
    try:
        body = response.json()
        payload = body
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
        http_status=status_code,
        response_body=body_text,
        upstream_request_id=_upstream_request_id(response, payload),
        retry_after_seconds=_retry_after_seconds(response),
    )


def list_provider_models(
    base_url: str,
    api_key: str | None,
    timeout_seconds: float,
    provider_type: str = "local",
) -> ModelListResult:
    """调用 OpenAI 兼容的 /models 接口，返回模型与审计信息。"""
    started = time.perf_counter()
    request_url = _url(base_url, "models")
    pinned_url, host_headers, extensions = _pinned_request(request_url, provider_type)
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.get(
                pinned_url,
                headers={**_headers(api_key), **host_headers},
                extensions=extensions,
            )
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
            http_status=response.status_code,
            response_body=response.text,
            upstream_request_id=_upstream_request_id(response),
        ) from exc

    rows = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise AiRequestError(
            "模型服务响应结构异常，缺少模型列表",
            error_type="invalid_response",
            latency_ms=latency_ms,
            http_status=response.status_code,
            response_body=response.text,
            upstream_request_id=_upstream_request_id(response, payload),
        )

    models = {
        str(row.get("id") or row.get("name") or "").strip()
        for row in rows
        if isinstance(row, dict) and (row.get("id") or row.get("name"))
    }
    return ModelListResult(
        models=sorted(models),
        latency_ms=latency_ms,
        request_url=request_url,
        response_body=response.text,
        http_status=response.status_code,
        upstream_request_id=_upstream_request_id(response, payload),
    )


def _content_text(message: object) -> str | None:
    """提取聊天响应中的文本内容。"""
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
    provider_type: str = "local",
) -> ChatResult:
    """直接调用一个 OpenAI 兼容的 /chat/completions 服务。"""
    started = time.perf_counter()
    payload = _chat_payload(model, messages, temperature=temperature, max_tokens=max_tokens)
    request_url = _url(base_url, "chat/completions")
    pinned_url, host_headers, extensions = _pinned_request(request_url, provider_type)
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.post(
                pinned_url,
                json=payload,
                headers={**_headers(api_key), **host_headers},
                extensions=extensions,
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
    response_body = response.text
    try:
        data = response.json()
        choice = data["choices"][0]
        if not isinstance(choice, dict):
            raise TypeError("choice is not an object")
        content = _content_text(choice["message"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise AiRequestError(
            "模型服务响应结构异常，缺少回复内容",
            error_type="invalid_response",
            latency_ms=latency_ms,
            http_status=response.status_code,
            response_body=response_body,
            upstream_request_id=_upstream_request_id(response),
        ) from exc
    if not content:
        raise AiRequestError(
            "模型返回了空回复",
            error_type="invalid_response",
            latency_ms=latency_ms,
            http_status=response.status_code,
            response_body=response_body,
            upstream_request_id=_upstream_request_id(response, data),
        )

    usage = data.get("usage") if isinstance(data, dict) else {}
    usage = usage if isinstance(usage, dict) else {}
    try:
        input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or input_tokens + output_tokens)
    except (ValueError, TypeError, OverflowError) as exc:
        raise AiRequestError(
            "模型服务返回的用量字段不是有效数字",
            error_type="invalid_response",
            latency_ms=latency_ms,
            http_status=response.status_code,
            response_body=response_body,
            upstream_request_id=_upstream_request_id(response, data),
        ) from exc
    cost_amount, cost_currency = _usage_cost(usage)
    return ChatResult(
        content=content,
        model=str(data.get("model") or model),
        latency_ms=latency_ms,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        finish_reason=str(choice.get("finish_reason") or "") or None,
        response_body=response_body,
        http_status=response.status_code,
        upstream_request_id=_upstream_request_id(response, data),
        cost_amount=cost_amount,
        cost_currency=cost_currency,
    )


def write_call_log(
    db: Session | None,
    *,
    request_id: str,
    attempt: int,
    provider_id: int | None,
    provider_name: str,
    model: str,
    requested_model: str | None = None,
    usage_scene: str,
    user_id: int | None,
    call_type: str,
    success: bool,
    latency_ms: int,
    fallback_used: bool,
    input_tokens: int = 0,
    output_tokens: int = 0,
    total_tokens: int = 0,
    request_url: str | None = None,
    request_method: str | None = None,
    http_status: int | None = None,
    upstream_request_id: str | None = None,
    is_stream: bool = False,
    finish_reason: str | None = None,
    request_body: object | None = None,
    response_body: object | None = None,
    cost_amount: Decimal | None = None,
    cost_currency: str | None = None,
    error_type: str | None = None,
    error_message: str | None = None,
) -> None:
    """用同库独立会话落日志，避免一次只读业务请求因日志而漏记。"""
    if db is None:
        return
    runtime = resolve_ai_settings(db)
    call_log = AiCallLog(
        request_id=request_id,
        attempt=attempt,
        user_id=user_id,
        usage_scene=usage_scene[:64],
        provider_id=provider_id,
        provider_name=provider_name[:128],
        requested_model=(requested_model or model)[:200],
        model=model[:200],
        call_type=call_type,
        success=success,
        latency_ms=max(latency_ms, 0),
        input_tokens=max(input_tokens, 0),
        output_tokens=max(output_tokens, 0),
        total_tokens=max(total_tokens, 0),
        fallback_used=fallback_used,
        request_url=request_url[:1024] if request_url else None,
        request_method=request_method[:8] if request_method else None,
        http_status=http_status,
        upstream_request_id=upstream_request_id[:128] if upstream_request_id else None,
        is_stream=is_stream,
        finish_reason=finish_reason[:64] if finish_reason else None,
        request_body=_capture_body(request_body, runtime),
        response_body=_capture_body(response_body, runtime),
        cost_amount=cost_amount,
        cost_currency=cost_currency,
        error_type=error_type,
        error_message=_safe_message(error_message)[:500] if error_message else None,
    )
    try:
        with Session(bind=db.get_bind(), expire_on_commit=False) as log_db:
            log_db.add(call_log)
            log_db.commit()
    except Exception:
        logger.exception("写入 AI 调用日志失败")


@dataclass(frozen=True)
class _ProviderCandidate:
    """一次网关调用可尝试的服务候选。"""
    provider_id: int | None
    name: str
    base_url: str
    provider_type: str
    api_key: str | None
    model: str
    timeout_seconds: float
    max_tokens: int | None = None
    config_error: str | None = None


def _candidate_from_provider(provider: AiProvider) -> _ProviderCandidate:
    """把数据库服务配置转换为调用候选。"""
    api_key = decrypt_api_key(provider.api_key_encrypted) if provider.api_key_encrypted else None
    config_error = None
    if provider.api_key_encrypted and api_key is None:
        config_error = "API Key 无法解密，请重新保存密钥"
    return _ProviderCandidate(
        provider_id=provider.id,
        name=provider.name,
        base_url=provider.base_url,
        provider_type=getattr(provider, "provider_type", "local"),
        api_key=api_key,
        model=provider.current_model or "",
        timeout_seconds=provider.timeout_seconds,
        max_tokens=provider.max_tokens,
        config_error=config_error,
    )


def _role_provider(db: Session, role: str) -> AiProvider | None:
    """读取默认或备用角色绑定的服务。"""
    return db.execute(
        select(AiProvider).where(
            AiProvider.role == role,
            AiProvider.is_active.is_(True),
            AiProvider.current_model.is_not(None),
            AiProvider.current_model != "",
        )
    ).scalar_one_or_none()


def has_available_model(db: Session | None = None) -> bool:
    """判断数据库里是否至少有一个可调用的默认或备用模型。"""
    if db is None:
        return False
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
    return configured is not None


def gateway_chat(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    *,
    db: Session | None = None,
    scene: str = "general",
    user_id: int | None = None,
    call_type: str = "business",
    response_parser: Callable[[str], Any] | None = None,
    max_tokens: int | None = None,
    min_interval_seconds: float = 0.0,
    rate_limit_retries: int = 0,
) -> Any | None:
    """按默认 → 备用调用；每次尝试都写一条审计记录。"""
    candidates: list[_ProviderCandidate] = []
    if db is not None:
        for role in ("default", "fallback"):
            provider = _role_provider(db, role)
            if provider is not None:
                candidates.append(_candidate_from_provider(provider))
    if not candidates:
        return None

    runtime = resolve_ai_settings(db)
    request_id = uuid4().hex
    # 整条降级链共享一份时间预算：单次超时再长也不会超预算，预算用完就停止降级，
    # 这样后端不会在前端已经超时之后还在后台继续调模型。
    deadline = _now() + runtime.total_timeout_seconds
    call_attempt = 0
    retry_limit = min(max(rate_limit_retries, 0), MAX_RATE_LIMIT_RETRIES)
    for candidate_index, candidate in enumerate(candidates, start=1):
        fallback_used = candidate_index > 1
        if candidate.config_error:
            call_attempt += 1
            write_call_log(
                db,
                request_id=request_id,
                attempt=call_attempt,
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
        try:
            validate_ai_base_url(candidate.base_url, candidate.provider_type)
        except ValueError as exc:
            call_attempt += 1
            write_call_log(
                db,
                request_id=request_id,
                attempt=call_attempt,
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
                error_message=str(exc),
            )
            continue

        slot = _provider_slot(candidate)
        rate_limit_retry = 0
        stop_candidates = False
        while True:
            call_attempt += 1
            queued_at = time.monotonic()
            with slot.lock:
                # 排队时间不算模型调用预算，否则并发时后来者还没发请求就超时。
                deadline += time.monotonic() - queued_at
                waited = _wait_for_provider_turn(slot, min_interval_seconds)
                deadline += waited

                timeout_seconds = attempt_timeout(candidate.timeout_seconds, deadline - _now())
                if timeout_seconds is None:
                    write_call_log(
                        db,
                        request_id=request_id,
                        attempt=call_attempt,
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
                        error_message=(
                            f"模型调用总预算（{runtime.total_timeout_seconds:g}s）"
                            "已用完，未再尝试该候选"
                        ),
                    )
                    stop_candidates = True
                    break

                call_max_tokens = max_tokens if max_tokens is not None else candidate.max_tokens
                request_url = _url(candidate.base_url, "chat/completions")
                request_body = _chat_payload(
                    candidate.model,
                    messages,
                    temperature=temperature,
                    max_tokens=call_max_tokens,
                )
                try:
                    result = perform_chat(
                        candidate.base_url,
                        candidate.api_key,
                        candidate.model,
                        messages,
                        temperature=temperature,
                        timeout_seconds=timeout_seconds,
                        max_tokens=call_max_tokens,
                        provider_type=candidate.provider_type,
                    )
                    parsed = response_parser(result.content) if response_parser else result.content
                except AiRequestError as exc:
                    write_call_log(
                        db,
                        request_id=request_id,
                        attempt=call_attempt,
                        provider_id=candidate.provider_id,
                        provider_name=candidate.name,
                        model=candidate.model,
                        usage_scene=scene,
                        user_id=user_id,
                        call_type=call_type,
                        success=False,
                        latency_ms=exc.latency_ms,
                        fallback_used=fallback_used,
                        request_url=request_url,
                        request_method="POST",
                        http_status=exc.http_status,
                        upstream_request_id=exc.upstream_request_id,
                        request_body=request_body,
                        response_body=exc.response_body,
                        error_type=exc.error_type,
                        error_message=exc.message,
                    )
                    logger.warning("模型调用失败 [%s] %s", exc.error_type, exc.message)
                    if exc.error_type == "rate_limit" and rate_limit_retry < retry_limit:
                        delay = exc.retry_after_seconds
                        if delay is None:
                            delay = min_interval_seconds if min_interval_seconds > 0 else 1.0
                        delay = min(max(delay, 0.0), 60.0)
                        rate_limit_retry += 1
                        logger.info("模型限流，%.1f 秒后重试第 %d 次", delay, rate_limit_retry)
                        if delay > 0:
                            _sleep(delay)
                            deadline += delay
                        continue
                    break
                except ValueError as exc:
                    write_call_log(
                        db,
                        request_id=request_id,
                        attempt=call_attempt,
                        provider_id=candidate.provider_id,
                        provider_name=candidate.name,
                        model=candidate.model,
                        usage_scene=scene,
                        user_id=user_id,
                        call_type=call_type,
                        success=False,
                        latency_ms=result.latency_ms,
                        fallback_used=fallback_used,
                        request_url=request_url,
                        request_method="POST",
                        http_status=result.http_status,
                        upstream_request_id=result.upstream_request_id,
                        finish_reason=result.finish_reason,
                        request_body=request_body,
                        response_body=result.response_body,
                        cost_amount=result.cost_amount,
                        cost_currency=result.cost_currency,
                        error_type="invalid_response",
                        error_message=str(exc),
                    )
                    break

                write_call_log(
                    db,
                    request_id=request_id,
                    attempt=call_attempt,
                    provider_id=candidate.provider_id,
                    provider_name=candidate.name,
                    requested_model=candidate.model,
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
                    request_url=request_url,
                    request_method="POST",
                    http_status=result.http_status,
                    upstream_request_id=result.upstream_request_id,
                    finish_reason=result.finish_reason,
                    request_body=request_body,
                    response_body=result.response_body,
                    cost_amount=result.cost_amount,
                    cost_currency=result.cost_currency,
                )
                return parsed
        if stop_candidates:
            break
    return None
