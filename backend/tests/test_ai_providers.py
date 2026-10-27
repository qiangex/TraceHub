"""AI 模型配置、加密存储、备用切换与调用审计。"""

from sqlalchemy import select

from app.models import AiCallLog, AiProvider
from app.services.ai import gateway
from app.services.ai import provider as provider_service


def _create_provider(client, headers, name: str = "本地 Ollama", **overrides):
    payload = {
        "name": name,
        "provider_type": "local",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key": "secret-key-1234",
        "current_model": "qwen2.5:7b",
        "timeout_seconds": 30,
        "is_active": True,
        **overrides,
    }
    response = client.post("/api/v1/ai/providers", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_provider_crud_masks_key_and_keeps_it_on_blank_update(client, auth_headers, db_session):
    created = _create_provider(client, auth_headers)
    assert created["has_api_key"] is True
    assert created["api_key_masked"] == "••••••••1234"
    assert "secret-key-1234" not in str(created)

    stored = db_session.get(AiProvider, created["id"])
    assert stored is not None
    assert stored.api_key_encrypted != "secret-key-1234"

    updated = client.patch(
        f"/api/v1/ai/providers/{created['id']}",
        json={"name": "本地模型", "api_key": ""},
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "本地模型"
    assert updated.json()["has_api_key"] is True

    cleared = client.patch(
        f"/api/v1/ai/providers/{created['id']}",
        json={"clear_api_key": True},
        headers=auth_headers,
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["has_api_key"] is False

    deleted = client.delete(f"/api/v1/ai/providers/{created['id']}", headers=auth_headers)
    assert deleted.status_code == 204


def test_only_one_default_and_one_fallback(client, auth_headers):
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
    created = _create_provider(client, auth_headers)
    monkeypatch.setattr(
        "app.services.ai_provider_service.list_provider_models",
        lambda base_url, api_key, timeout: (["qwen2.5:7b", "llama3.2:3b"], 42),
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


def test_default_failure_falls_back_and_records_tokens(
    client,
    auth_headers,
    admin_user,
    monkeypatch,
    db_session,
):
    primary = _create_provider(client, auth_headers, "主模型")
    fallback = _create_provider(client, auth_headers, "备用模型", current_model="fallback-model")
    client.post(f"/api/v1/ai/providers/{primary['id']}/default", headers=auth_headers)
    client.post(f"/api/v1/ai/providers/{fallback['id']}/fallback", headers=auth_headers)

    calls: list[str] = []

    def fake_perform_chat(
        base_url, api_key, model, messages, *, temperature, timeout_seconds, max_tokens=None
    ):
        calls.append(model)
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

    content = provider_service.chat(
        [{"role": "user", "content": "hello"}],
        db=db_session,
        scene="ai.test",
        user_id=admin_user.id,
    )
    assert content == "备用回复"
    assert calls == ["qwen2.5:7b", "fallback-model"]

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


def test_environment_configuration_remains_compatible(client, auth_headers, monkeypatch, db_session):
    from app.core.config import settings

    monkeypatch.setattr(settings, "ai_provider", "openai", raising=False)
    monkeypatch.setattr(settings, "ai_api_key", "env-key", raising=False)
    monkeypatch.setattr(settings, "ai_base_url", "https://example.invalid/v1", raising=False)
    monkeypatch.setattr(settings, "ai_model", "env-model", raising=False)
    monkeypatch.setattr(
        gateway,
        "perform_chat",
        lambda *args, **kwargs: gateway.ChatResult(
            content="env reply",
            model="env-model",
            latency_ms=10,
            input_tokens=1,
            output_tokens=1,
            total_tokens=2,
        ),
    )

    assert provider_service.llm_available(db_session) is True
    assert provider_service.chat([{"role": "user", "content": "hi"}], db=db_session) == "env reply"

    db_session.expire_all()
    log = db_session.execute(select(AiCallLog)).scalar_one()
    assert log.provider_name.startswith("环境变量")
    assert log.model == "env-model"
    assert log.total_tokens == 2


def test_call_log_summary_and_options(client, auth_headers):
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

    login = client.post("/api/v1/auth/login", json={"username": "ai-viewer", "password": "pass1234"})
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
    assert gateway.attempt_timeout(60, 5) == 5
    assert gateway.attempt_timeout(3, 5) == 3
    # 剩余预算不足 1 秒时不再发起连接
    assert gateway.attempt_timeout(60, 0.5) is None


def test_effective_timeout_never_exceeds_total_budget(monkeypatch):
    monkeypatch.setattr(gateway.settings, "ai_total_timeout_seconds", 10.0, raising=False)
    assert gateway.effective_timeout(60) == 10.0
    assert gateway.effective_timeout(4) == 4.0


def test_provider_single_calls_use_total_budget(client, auth_headers, monkeypatch, db_session):
    created = _create_provider(client, auth_headers, timeout_seconds=300)
    monkeypatch.setattr(gateway.settings, "ai_total_timeout_seconds", 10.0, raising=False)
    captured: dict[str, float] = {}

    def fake_list(base_url, api_key, timeout):
        captured["timeout"] = timeout
        return ["qwen2.5:7b"], 1

    monkeypatch.setattr("app.services.ai_provider_service.list_provider_models", fake_list)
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
    primary = _create_provider(client, auth_headers, "主模型")
    fallback = _create_provider(client, auth_headers, "备用模型", current_model="fallback-model")
    client.post(f"/api/v1/ai/providers/{primary['id']}/default", headers=auth_headers)
    client.post(f"/api/v1/ai/providers/{fallback['id']}/fallback", headers=auth_headers)

    monkeypatch.setattr(gateway.settings, "ai_total_timeout_seconds", 5.0, raising=False)
    attempted: list[tuple[str, float]] = []

    def fake_perform_chat(
        base_url, api_key, model, messages, *, temperature, timeout_seconds, max_tokens=None
    ):
        attempted.append((model, timeout_seconds))
        raise gateway.AiRequestError("模型调用超时", error_type="timeout", latency_ms=5000)

    # _now() 依次返回：算 deadline、第一次尝试前、第二次尝试前（预算已被第一次耗尽）
    ticks = iter([0.0, 0.0, 5.0])
    monkeypatch.setattr(gateway, "_now", lambda: next(ticks))
    monkeypatch.setattr(gateway, "perform_chat", fake_perform_chat)

    assert provider_service.chat([{"role": "user", "content": "hi"}], db=db_session, scene="ai.budget") is None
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
