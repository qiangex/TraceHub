"""AI 模型配置、加密存储、备用切换与调用审计。"""

import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from app.models import AiCallLog, AiProvider, AiSetting
from app.services.ai import chat as chat_service
from app.services.ai import gateway
from app.services.ai.setting import AiRuntimeSettings


@pytest.mark.parametrize("bad_tokens", ["invalid", [1], {"count": 1}, float("inf")])
def test_bad_usage_falls_back_and_records_failure(
    client,
    auth_headers,
    admin_user,
    db_session,
    monkeypatch,
    bad_tokens,
):
    """上游用量字段畸形时记录失败并调用备用模型。"""
    primary = _create_provider(client, auth_headers, "主模型")
    fallback = _create_provider(client, auth_headers, "备用模型", current_model="fallback-model")
    client.post(f"/api/v1/ai/providers/{primary['id']}/default", headers=auth_headers)
    client.post(f"/api/v1/ai/providers/{fallback['id']}/fallback", headers=auth_headers)
    calls = []

    class FakeClient:
        """模拟真实 HTTP 响应，保留网关用量解析与降级逻辑。"""

        def __init__(self, **kwargs):
            """接收 HTTP 客户端配置。"""

        def __enter__(self):
            """返回测试客户端。"""
            return self

        def __exit__(self, *args):
            """结束测试请求。"""

        def post(self, url, *, json, **kwargs):
            """主模型返回畸形用量，备用模型返回正常回复。"""
            calls.append(json["model"])
            usage = {"prompt_tokens": bad_tokens} if len(calls) == 1 else {"prompt_tokens": 2}
            response = (
                httpx.Response(
                    200,
                    json={
                        "choices": [{"message": {"content": "备用回复"}}],
                        "usage": usage,
                    },
                )
                if bad_tokens != float("inf") or len(calls) > 1
                else httpx.Response(
                    200,
                    content=b'{"choices":[{"message":{"content":"reply"}}],"usage":{"prompt_tokens":1e999}}',
                )
            )
            return response

    monkeypatch.setattr(gateway.httpx, "Client", FakeClient)
    result = gateway.gateway_chat([{"role": "user", "content": "hello"}], db=db_session, scene="ai.bad_usage")
    assert result == "备用回复"
    assert calls == ["qwen2.5:7b", "fallback-model"]
    logs = list(db_session.execute(select(AiCallLog).order_by(AiCallLog.attempt)).scalars())
    assert len(logs) == 2
    assert logs[0].error_type == "invalid_response"
    assert logs[0].success is False
    assert logs[1].fallback_used is logs[1].success is True
    assert logs[1].input_tokens == 2


def _create_provider(client, headers, name: str = "本地 Ollama", **overrides):
    """创建测试用模型服务并返回响应。"""
    payload = {
        "name": name,
        "provider_type": "local",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key": "secret-key-1234",
        "current_model": "qwen2.5:7b",
        "timeout_seconds": 30,
        "max_tokens": 2048,
        "is_active": True,
        **overrides,
    }
    response = client.post("/api/v1/ai/providers", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _set_ai_settings(db_session, **overrides) -> None:
    """更新 AI 全局设置。"""
    row = db_session.get(AiSetting, 1)
    if row is None:
        row = AiSetting(
            id=1,
            total_timeout_seconds=25.0,
            log_capture_bodies=True,
            log_body_max_chars=100_000,
        )
        db_session.add(row)
    for field_name, value in overrides.items():
        setattr(row, field_name, value)
    db_session.commit()


def test_provider_crud_masks_key_and_keeps_it_on_blank_update(client, auth_headers, db_session):
    """验证模型服务增删改查、密钥脱敏和空值更新保留原密钥。"""
    created = _create_provider(client, auth_headers)
    assert created["has_api_key"] is True
    assert created["api_key_masked"] == "••••••••1234"
    assert "secret-key-1234" not in str(created)

    stored = db_session.get(AiProvider, created["id"])
    assert stored is not None
    assert stored.api_key_encrypted != "secret-key-1234"
    assert stored.max_tokens == 2048

    updated = client.patch(
        f"/api/v1/ai/providers/{created['id']}",
        json={"name": "本地模型", "api_key": "", "max_tokens": 4096},
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "本地模型"
    assert updated.json()["has_api_key"] is True
    assert updated.json()["max_tokens"] == 4096

    cleared = client.patch(
        f"/api/v1/ai/providers/{created['id']}",
        json={"clear_api_key": True},
        headers=auth_headers,
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["has_api_key"] is False

    deleted = client.delete(f"/api/v1/ai/providers/{created['id']}", headers=auth_headers)
    assert deleted.status_code == 204


def test_provider_blank_name_is_rejected(client, auth_headers):
    """必填名称全为空白时返回校验错误，而不是触发 NOT NULL。"""
    response = client.post(
        "/api/v1/ai/providers",
        json={"name": "   ", "provider_type": "local", "base_url": "http://127.0.0.1:11434/v1"},
        headers=auth_headers,
    )
    assert response.status_code == 422, response.text


def test_provider_base_url_rejects_ssrf_and_credentials(client, auth_headers):
    """验证服务地址会拒绝 SSRF 目标和内嵌凭据。"""
    for base_url in ("http://127.0.0.1:11434/v1", "http://192.168.1.10:11434/v1"):
        response = client.post(
            "/api/v1/ai/providers",
            json={
                "name": f"外部私网-{base_url}",
                "provider_type": "external",
                "base_url": base_url,
                "current_model": "test-model",
            },
            headers=auth_headers,
        )
        assert response.status_code == 400, response.text
        assert "不能指向回环、私网或保留地址" in response.json()["detail"]

    credentials = client.post(
        "/api/v1/ai/providers",
        json={
            "name": "带凭据地址",
            "provider_type": "external",
            "base_url": "http://user:password@127.0.0.1:11434/v1",
            "current_model": "test-model",
        },
        headers=auth_headers,
    )
    assert credentials.status_code == 400, credentials.text
    assert credentials.json()["detail"] == "Base URL 不能包含用户名或密码"


def test_local_provider_requires_allowlisted_host(client, auth_headers):
    """验证本地模型服务只允许白名单主机。"""
    response = client.post(
        "/api/v1/ai/providers",
        json={
            "name": "未授权本地地址",
            "provider_type": "local",
            "base_url": "http://192.168.1.10:11434/v1",
            "current_model": "test-model",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "本地模型地址不在允许的主机白名单内"


def test_model_request_keeps_host_and_sni(monkeypatch):
    """验证模型请求使用固定 IP，同时保留原始 Host 和 SNI。"""
    calls = []

    class FakeResponse:
        """模拟 httpx 响应的最小接口。"""
        status_code = 200
        headers = {}
        is_error = False
        reason_phrase = "OK"

        def __init__(self, payload: dict):
            """保存响应体并生成文本表示。"""
            self._payload = payload
            self.text = str(payload)

        def json(self):
            """返回预设 JSON 数据。"""
            return self._payload

    class FakeClient:
        """模拟 httpx 客户端并按请求返回预设响应。"""
        def __init__(self, *args, **kwargs):
            """接受 httpx 客户端参数但不建立真实连接。"""
            pass

        def __enter__(self):
            """返回客户端自身以支持 with 语句。"""
            return self

        def __exit__(self, *args):
            """退出 with 语句时不吞异常。"""
            return False

        def get(self, url, **kwargs):
            """返回预设的 GET 响应。"""
            calls.append(("GET", url, kwargs))
            return FakeResponse({"data": [{"id": "pinned-model"}]})

        def post(self, url, **kwargs):
            """返回预设的 POST 响应。"""
            calls.append(("POST", url, kwargs))
            return FakeResponse(
                {
                    "model": "pinned-model",
                    "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                    "usage": {},
                }
            )

    def fake_getaddrinfo(host, port, *args, **kwargs):
        """返回可控的 DNS 解析结果。"""
        assert host == "api.example.com"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr("app.core.ai_security.socket.getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(gateway.httpx, "Client", FakeClient)

    models = gateway.list_provider_models(
        "https://api.example.com/v1",
        "secret",
        5,
        provider_type="external",
    )
    chat = gateway.perform_chat(
        "https://api.example.com/v1",
        "secret",
        "pinned-model",
        [{"role": "user", "content": "hi"}],
        temperature=0.2,
        timeout_seconds=5,
        provider_type="external",
    )

    assert models.models == ["pinned-model"]
    assert chat.content == "ok"
    assert [call[1] for call in calls] == [
        "https://93.184.216.34/v1/models",
        "https://93.184.216.34/v1/chat/completions",
    ]
    for _, _, kwargs in calls:
        assert kwargs["headers"]["Host"] == "api.example.com"
        assert kwargs["extensions"] == {"sni_hostname": "api.example.com"}


def test_provider_base_url_change_requires_new_api_key(client, auth_headers):
    """验证修改服务地址时必须重新填写密钥。"""
    created = _create_provider(client, auth_headers)
    response = client.patch(
        f"/api/v1/ai/providers/{created['id']}",
        json={"base_url": "http://localhost:11434/v1"},
        headers=auth_headers,
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "修改模型地址时必须重新提供 API Key，或先清除旧 Key"

    rotated = client.patch(
        f"/api/v1/ai/providers/{created['id']}",
        json={
            "base_url": "http://localhost:11434/v1",
            "api_key": "rotated-secret",
        },
        headers=auth_headers,
    )
    assert rotated.status_code == 200, rotated.text
    assert rotated.json()["base_url"] == "http://localhost:11434/v1"


def test_only_one_default_and_one_fallback(client, auth_headers):
    """验证默认模型和备用模型各只能有一个。"""
    first = _create_provider(client, auth_headers, "配置 A")
    second = _create_provider(client, auth_headers, "配置 B")

    default = client.post(f"/api/v1/ai/providers/{first['id']}/default", headers=auth_headers)
    assert default.status_code == 200, default.text
    assert default.json()["role"] == "default"

    default_again = client.post(f"/api/v1/ai/providers/{second['id']}/default", headers=auth_headers)
    assert default_again.status_code == 200, default_again.text

    providers = client.get("/api/v1/ai/providers", headers=auth_headers).json()
    assert [item["id"] for item in providers if item["role"] == "default"] == [second["id"]]

    fallback = client.post(f"/api/v1/ai/providers/{first['id']}/fallback", headers=auth_headers)
    assert fallback.status_code == 200, fallback.text
    assert fallback.json()["role"] == "fallback"


def test_role_model_cannot_be_disabled_or_cleared(client, auth_headers, db_session):
    """验证承担角色的模型不能被停用或清空。"""
    provider = _create_provider(client, auth_headers)
    assert client.post(f"/api/v1/ai/providers/{provider['id']}/default", headers=auth_headers).status_code == 200

    disabled = client.patch(
        f"/api/v1/ai/providers/{provider['id']}",
        json={"is_active": False},
        headers=auth_headers,
    )
    assert disabled.status_code == 400
    assert "保持启用" in disabled.json()["detail"]

    cleared = client.patch(
        f"/api/v1/ai/providers/{provider['id']}",
        json={"current_model": None},
        headers=auth_headers,
    )
    assert cleared.status_code == 400

    db_session.expire_all()
    stored = db_session.get(AiProvider, provider["id"])
    assert stored is not None
    assert stored.is_active is True
    assert stored.current_model == "qwen2.5:7b"


def test_provider_models_are_cached_and_audited(client, auth_headers, monkeypatch, db_session):
    """验证模型列表会缓存并写入审计日志。"""
    created = _create_provider(client, auth_headers)
    _set_ai_settings(db_session, log_capture_bodies=True)
    monkeypatch.setattr(
        "app.services.ai.provider.list_provider_models",
        lambda base_url, api_key, timeout, provider_type="local": gateway.ModelListResult(
            models=["qwen2.5:7b", "llama3.2:3b"],
            latency_ms=42,
            request_url=f"{base_url}/models",
            response_body='{"data":[]}',
            http_status=200,
        ),
    )

    response = client.get(f"/api/v1/ai/providers/{created['id']}/models", headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["models"] == ["qwen2.5:7b", "llama3.2:3b"]

    db_session.expire_all()
    stored = db_session.get(AiProvider, created["id"])
    assert stored is not None
    assert stored.available_models == ["qwen2.5:7b", "llama3.2:3b"]
    log = db_session.execute(
        select(AiCallLog).where(AiCallLog.call_type == "model_refresh")
    ).scalar_one()
    assert log.success is True
    assert log.latency_ms == 42
    assert log.request_url.endswith("/models")
    assert log.request_method == "GET"
    assert log.http_status == 200
    assert log.response_body == '{"data":[]}'


def test_provider_test_endpoints_and_fields_are_removed(client, auth_headers):
    """验证旧的测试接口和相关字段已经移除。"""
    created = _create_provider(client, auth_headers)

    for endpoint in ("test-connection", "test-chat"):
        response = client.post(
            f"/api/v1/ai/providers/{created['id']}/{endpoint}",
            json={"prompt": "请只回复 OK。"},
            headers=auth_headers,
        )
        assert response.status_code == 404

    providers = client.get("/api/v1/ai/providers", headers=auth_headers)
    assert providers.status_code == 200
    assert all(not key.startswith("last_test_") for key in providers.json()[0])


def test_default_failure_falls_back_and_records_tokens(
    client,
    auth_headers,
    admin_user,
    monkeypatch,
    db_session,
):
    """验证默认模型失败后会切换备用并记录 token。"""
    primary = _create_provider(client, auth_headers, "主模型")
    fallback = _create_provider(
        client,
        auth_headers,
        "备用模型",
        current_model="fallback-model",
        max_tokens=4096,
    )
    client.post(f"/api/v1/ai/providers/{primary['id']}/default", headers=auth_headers)
    client.post(f"/api/v1/ai/providers/{fallback['id']}/fallback", headers=auth_headers)

    calls: list[tuple[str, int | None]] = []

    def fake_perform_chat(
        base_url,
        api_key,
        model,
        messages,
        *,
        temperature,
        timeout_seconds,
        max_tokens=None,
        provider_type="local",
    ):
        """记录网关调用并返回预设结果。"""
        calls.append((model, max_tokens))
        if model == "qwen2.5:7b":
            raise gateway.AiRequestError("HTTP 429: rate limited", error_type="rate_limit", latency_ms=120)
        return gateway.ChatResult(
            content="备用回复",
            model=model,
            latency_ms=88,
            input_tokens=12,
            output_tokens=5,
            total_tokens=17,
        )

    monkeypatch.setattr(gateway, "perform_chat", fake_perform_chat)

    content = chat_service.chat(
        [{"role": "user", "content": "hello"}],
        db=db_session,
        scene="ai.test",
        user_id=admin_user.id,
    )
    assert content == "备用回复"
    assert calls == [("qwen2.5:7b", 2048), ("fallback-model", 4096)]

    db_session.expire_all()
    logs = list(
        db_session.execute(
            select(AiCallLog).where(AiCallLog.usage_scene == "ai.test").order_by(AiCallLog.attempt)
        ).scalars()
    )
    assert len(logs) == 2
    assert logs[0].success is False
    assert logs[0].error_type == "rate_limit"
    assert logs[1].success is True
    assert logs[1].fallback_used is True
    assert logs[1].total_tokens == 17
    assert logs[0].request_id == logs[1].request_id


def test_success_log_keeps_requested_and_upstream_models(
    client,
    auth_headers,
    admin_user,
    monkeypatch,
    db_session,
):
    """验证成功日志同时保留请求模型和上游模型。"""
    provider = _create_provider(client, auth_headers, current_model="requested-model")
    client.post(f"/api/v1/ai/providers/{provider['id']}/default", headers=auth_headers)

    monkeypatch.setattr(
        gateway,
        "perform_chat",
        lambda *args, **kwargs: gateway.ChatResult(
            content="ok",
            model="upstream-model",
            latency_ms=12,
            input_tokens=1,
            output_tokens=1,
            total_tokens=2,
        ),
    )

    content = chat_service.chat(
        [{"role": "user", "content": "hello"}],
        db=db_session,
        scene="ai.alias",
        user_id=admin_user.id,
    )
    assert content == "ok"

    db_session.expire_all()
    log = db_session.execute(select(AiCallLog).where(AiCallLog.usage_scene == "ai.alias")).scalar_one()
    assert log.requested_model == "requested-model"
    assert log.model == "upstream-model"
    assert log.cost_amount is None
    assert log.cost_currency is None

    response = client.get("/api/v1/ai/call-logs?model=requested-model", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["requested_model"] == "requested-model"
    assert response.json()["items"][0]["model"] == "upstream-model"


def test_call_log_detail_keeps_request_and_response_bodies(
    client,
    auth_headers,
    admin_user,
    monkeypatch,
    db_session,
):
    """验证调用详情保留请求体和响应体。"""
    provider = _create_provider(client, auth_headers)
    _set_ai_settings(db_session, log_capture_bodies=True)
    client.post(f"/api/v1/ai/providers/{provider['id']}/default", headers=auth_headers)

    monkeypatch.setattr(
        gateway,
        "perform_chat",
        lambda *args, **kwargs: gateway.ChatResult(
            content="完整回复",
            model="qwen2.5:7b",
            latency_ms=25,
            input_tokens=3,
            output_tokens=4,
            total_tokens=7,
            finish_reason="stop",
            response_body='{"id":"chatcmpl-upstream","choices":[{"message":{"content":"完整回复"}}]}',
            http_status=200,
            upstream_request_id="chatcmpl-upstream",
            cost_amount=Decimal("0.00123456"),
            cost_currency="USD",
        ),
    )

    content = chat_service.chat(
        [
            {"role": "system", "content": "请完整记录提示词"},
            {"role": "user", "content": "查看详情"},
        ],
        db=db_session,
        scene="ai.audit",
        user_id=admin_user.id,
    )
    assert content == "完整回复"

    db_session.expire_all()
    log = db_session.execute(select(AiCallLog).where(AiCallLog.usage_scene == "ai.audit")).scalar_one()
    assert log.request_url.endswith("/chat/completions")
    assert log.request_method == "POST"
    assert log.http_status == 200
    assert log.upstream_request_id == "chatcmpl-upstream"
    assert log.finish_reason == "stop"
    assert log.cost_amount == Decimal("0.00123456")
    assert log.cost_currency == "USD"
    assert "请完整记录提示词" in (log.request_body or "")
    assert "完整回复" in (log.response_body or "")

    listing = client.get("/api/v1/ai/call-logs", headers=auth_headers)
    assert listing.status_code == 200
    item = listing.json()["items"][0]
    assert item["http_status"] == 200
    assert item["cost_amount"] == "0.00123456"
    assert item["cost_currency"] == "USD"
    assert "request_body" not in item
    assert "response_body" not in item

    detail = client.get(f"/api/v1/ai/call-logs/{log.id}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    assert "请完整记录提示词" in detail.json()["request_body"]
    assert "完整回复" in detail.json()["response_body"]


def test_failed_call_detail_keeps_upstream_error_body(
    client,
    auth_headers,
    monkeypatch,
    db_session,
):
    """验证失败调用详情保留上游错误响应。"""
    provider = _create_provider(client, auth_headers)
    _set_ai_settings(db_session, log_capture_bodies=True)
    client.post(f"/api/v1/ai/providers/{provider['id']}/default", headers=auth_headers)

    def fail_chat(*args, **kwargs):
        """模拟模型调用失败。"""
        raise gateway.AiRequestError(
            "HTTP 429: rate limited",
            error_type="rate_limit",
            latency_ms=120,
            http_status=429,
            response_body='{"error":{"message":"rate limited"},"request_id":"req-error-1"}',
            upstream_request_id="req-error-1",
        )

    monkeypatch.setattr(gateway, "perform_chat", fail_chat)
    assert (
        chat_service.chat(
            [{"role": "user", "content": "触发限流"}],
            db=db_session,
            scene="ai.audit_error",
        )
        is None
    )

    db_session.expire_all()
    log = db_session.execute(
        select(AiCallLog).where(AiCallLog.usage_scene == "ai.audit_error")
    ).scalar_one()
    detail = client.get(f"/api/v1/ai/call-logs/{log.id}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["http_status"] == 429
    assert detail.json()["upstream_request_id"] == "req-error-1"
    assert "rate limited" in detail.json()["response_body"]
    assert "触发限流" in detail.json()["request_body"]


def test_call_log_body_capture_is_bounded_and_can_be_disabled(
    client,
    auth_headers,
    monkeypatch,
    db_session,
):
    """验证请求响应体捕获有上限且可以关闭。"""
    provider = _create_provider(client, auth_headers)
    client.post(f"/api/v1/ai/providers/{provider['id']}/default", headers=auth_headers)
    _set_ai_settings(db_session, log_body_max_chars=80)
    monkeypatch.setattr(
        gateway,
        "perform_chat",
        lambda *args, **kwargs: gateway.ChatResult(
            content="x" * 200,
            model="qwen2.5:7b",
            latency_ms=1,
            response_body="y" * 200,
            http_status=200,
        ),
    )

    chat_service.chat(
        [{"role": "user", "content": "长内容" * 50}],
        db=db_session,
        scene="ai.audit_truncate",
    )
    db_session.expire_all()
    log = db_session.execute(
        select(AiCallLog).where(AiCallLog.usage_scene == "ai.audit_truncate")
    ).scalar_one()
    assert "内容已截断" in (log.request_body or "")
    assert "内容已截断" in (log.response_body or "")

    _set_ai_settings(db_session, log_capture_bodies=False)
    chat_service.chat(
        [{"role": "user", "content": "不再记录正文"}],
        db=db_session,
        scene="ai.audit_disabled",
    )
    db_session.expire_all()
    disabled = db_session.execute(
        select(AiCallLog).where(AiCallLog.usage_scene == "ai.audit_disabled")
    ).scalar_one()
    assert disabled.request_body is None
    assert disabled.response_body is None


def test_gateway_without_database_provider_returns_none(db_session):
    """验证数据库没有可用服务时网关返回空。"""
    assert chat_service.is_llm_available(db_session) is False
    assert chat_service.chat([{"role": "user", "content": "hi"}], db=db_session) is None


def test_ai_settings_defaults_and_update(client, auth_headers, db_session):
    """验证 AI 设置的默认值和更新行为。"""
    defaults = client.get("/api/v1/ai/settings", headers=auth_headers)
    assert defaults.status_code == 200, defaults.text
    assert defaults.json() == {
        "total_timeout_seconds": 25.0,
        "log_capture_bodies": False,
        "log_body_max_chars": 100_000,
    }

    updated = client.patch(
        "/api/v1/ai/settings",
        json={
            "total_timeout_seconds": 18,
            "log_capture_bodies": False,
            "log_body_max_chars": 20_000,
        },
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json() == {
        "total_timeout_seconds": 18.0,
        "log_capture_bodies": False,
        "log_body_max_chars": 20_000,
    }

    db_session.expire_all()
    row = db_session.get(AiSetting, 1)
    assert row is not None
    assert row.total_timeout_seconds == 18.0
    assert row.log_capture_bodies is False
    assert row.log_body_max_chars == 20_000


def test_call_log_summary_and_options(client, auth_headers):
    """验证调用日志概览和筛选选项。"""
    provider = _create_provider(client, auth_headers)
    client.post(f"/api/v1/ai/providers/{provider['id']}/default", headers=auth_headers)

    summary = client.get("/api/v1/ai/call-logs/summary", headers=auth_headers)
    assert summary.status_code == 200, summary.text
    assert summary.json()["calls"] == 0

    logs = client.get("/api/v1/ai/call-logs", headers=auth_headers)
    assert logs.status_code == 200, logs.text
    assert logs.json()["items"] == []

    options = client.get("/api/v1/ai/call-logs/options", headers=auth_headers)
    assert options.status_code == 200, options.text
    assert options.json()["scenes"] == []


def test_non_admin_cannot_manage_providers(client, auth_headers, db_session):
    """验证非管理员不能管理模型服务。"""
    from app.core.security import hash_password
    from app.models import Menu, Role, User

    role = Role(role_name="模型查看", role_key="ai_viewer", role_sort=1, data_scope="1", status="0")
    role.menus.append(db_session.execute(select(Menu).where(Menu.route_name == "sys_ai_models")).scalar_one())
    user = User(
        username="ai-viewer",
        display_name="模型查看员",
        hashed_password=hash_password("pass1234"),
        roles=[role],
    )
    db_session.add(user)
    db_session.commit()

    login = client.post("/api/v1/system/auth/login", json={"username": "ai-viewer", "password": "pass1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/ai/providers", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/v1/ai/providers",
            json={
                "name": "越权配置",
                "provider_type": "local",
                "base_url": "http://127.0.0.1:11434/v1",
                "current_model": "qwen",
            },
            headers=headers,
        ).status_code
        == 403
    )


def test_attempt_timeout_bounds_each_try_by_remaining_budget():
    """验证单次尝试超时受剩余总预算限制。"""
    assert gateway.attempt_timeout(60, 5) == 5
    assert gateway.attempt_timeout(3, 5) == 3
    # 剩余预算不足 1 秒时不再发起连接
    assert gateway.attempt_timeout(60, 0.5) is None


def test_upstream_cost_is_optional_and_keeps_reported_currency():
    """验证上游费用可选且保留上游上报的币种。"""
    assert gateway._usage_cost({"prompt_tokens": 10}) == (None, None)
    assert gateway._usage_cost({"cost": "0.00123456", "currency": "CNY"}) == (
        Decimal("0.00123456"),
        "CNY",
    )


def test_effective_timeout_never_exceeds_total_budget():
    """验证有效超时不会超过总预算。"""
    assert gateway.effective_timeout(60, 10.0) == 10.0
    assert gateway.effective_timeout(4, 10.0) == 4.0


def test_provider_single_calls_use_total_budget(client, auth_headers, monkeypatch, db_session):
    """验证单服务调用同样使用总预算。"""
    created = _create_provider(client, auth_headers, timeout_seconds=300)
    _set_ai_settings(db_session, total_timeout_seconds=10.0)
    captured: dict[str, float] = {}

    def fake_list(base_url, api_key, timeout, provider_type="local"):
        """返回预设的模型列表。"""
        captured["timeout"] = timeout
        return gateway.ModelListResult(models=["qwen2.5:7b"], latency_ms=1, request_url=f"{base_url}/models")

    monkeypatch.setattr("app.services.ai.provider.list_provider_models", fake_list)
    response = client.get(f"/api/v1/ai/providers/{created['id']}/models", headers=auth_headers)
    assert response.status_code == 200, response.text
    assert captured["timeout"] == 10.0


def test_gateway_stops_falling_back_once_budget_is_spent(
    client,
    auth_headers,
    admin_user,
    monkeypatch,
    db_session,
):
    """验证预算耗尽后停止继续降级尝试。"""
    primary = _create_provider(client, auth_headers, "主模型")
    fallback = _create_provider(client, auth_headers, "备用模型", current_model="fallback-model")
    client.post(f"/api/v1/ai/providers/{primary['id']}/default", headers=auth_headers)
    client.post(f"/api/v1/ai/providers/{fallback['id']}/fallback", headers=auth_headers)

    _set_ai_settings(db_session, total_timeout_seconds=5.0)
    attempted: list[tuple[str, float]] = []

    def fake_perform_chat(
        base_url,
        api_key,
        model,
        messages,
        *,
        temperature,
        timeout_seconds,
        max_tokens=None,
        provider_type="local",
    ):
        """记录网关调用并返回预设结果。"""
        attempted.append((model, timeout_seconds))
        raise gateway.AiRequestError("模型调用超时", error_type="timeout", latency_ms=5000)

    # _now() 依次返回：算 deadline、第一次尝试前、第二次尝试前（预算已被第一次耗尽）
    ticks = iter([0.0, 0.0, 5.0])
    monkeypatch.setattr(gateway, "_now", lambda: next(ticks))
    monkeypatch.setattr(gateway, "perform_chat", fake_perform_chat)

    assert chat_service.chat([{"role": "user", "content": "hi"}], db=db_session, scene="ai.budget") is None
    # 只尝试了默认模型，备用模型因为没预算被直接跳过
    assert attempted == [("qwen2.5:7b", 5.0)]

    db_session.expire_all()
    logs = list(
        db_session.execute(
            select(AiCallLog).where(AiCallLog.usage_scene == "ai.budget").order_by(AiCallLog.attempt)
        ).scalars()
    )
    assert [log.attempt for log in logs] == [1, 2]
    assert logs[0].error_type == "timeout"
    assert logs[1].error_type == "timeout"
    assert "总预算" in (logs[1].error_message or "")


def test_gateway_serializes_calls_for_the_same_model(monkeypatch):
    """验证同一模型的并发调用会被串行化。"""
    provider = SimpleNamespace(
        id=None,
        name="串行模型",
        base_url="http://127.0.0.1:11434/v1",
        api_key_encrypted=None,
        current_model="serial-model",
        timeout_seconds=30,
        max_tokens=2048,
    )
    monkeypatch.setattr(
        gateway,
        "_role_provider",
        lambda db, role: provider if role == "default" else None,
    )
    monkeypatch.setattr(gateway, "write_call_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(gateway, "resolve_ai_settings", lambda db: AiRuntimeSettings())
    active = 0
    max_active = 0
    guard = threading.Lock()

    def fake_perform_chat(
        base_url,
        api_key,
        model,
        messages,
        *,
        temperature,
        timeout_seconds,
        max_tokens=None,
        provider_type="local",
    ):
        """记录网关调用并返回预设结果。"""
        nonlocal active, max_active
        with guard:
            active += 1
            max_active = max(max_active, active)
        time.sleep(0.03)
        with guard:
            active -= 1
        return gateway.ChatResult(content="ok", model=model, latency_ms=1)

    monkeypatch.setattr(gateway, "perform_chat", fake_perform_chat)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda _: gateway.gateway_chat(
                    [{"role": "user", "content": "hi"}],
                    db=object(),
                ),
                range(2),
            )
        )

    assert results == ["ok", "ok"]
    assert max_active == 1


def test_gateway_retries_rate_limit_and_honors_output_budget(monkeypatch):
    """验证网关会重试限流并遵守输出 token 预算。"""
    provider = SimpleNamespace(
        id=None,
        name="重试模型",
        base_url="http://127.0.0.1:11434/v1",
        api_key_encrypted=None,
        current_model="retry-model",
        timeout_seconds=30,
        max_tokens=2048,
    )
    monkeypatch.setattr(
        gateway,
        "_role_provider",
        lambda db, role: provider if role == "default" else None,
    )
    monkeypatch.setattr(gateway, "write_call_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(gateway, "resolve_ai_settings", lambda db: AiRuntimeSettings())
    calls: list[int | None] = []
    sleeps: list[float] = []

    def fake_perform_chat(
        base_url,
        api_key,
        model,
        messages,
        *,
        temperature,
        timeout_seconds,
        max_tokens=None,
        provider_type="local",
    ):
        """记录网关调用并返回预设结果。"""
        calls.append(max_tokens)
        if len(calls) == 1:
            raise gateway.AiRequestError(
                "HTTP 429: rate limited",
                error_type="rate_limit",
                retry_after_seconds=0.25,
            )
        return gateway.ChatResult(content="重试成功", model=model, latency_ms=1)

    monkeypatch.setattr(gateway, "perform_chat", fake_perform_chat)
    monkeypatch.setattr(gateway, "_sleep", sleeps.append)

    result = gateway.gateway_chat(
        [{"role": "user", "content": "hi"}],
        db=object(),
        max_tokens=4096,
        rate_limit_retries=1,
    )

    assert result == "重试成功"
    assert calls == [4096, 4096]
    assert sleeps == [0.25]
