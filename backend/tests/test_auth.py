"""登录与权限。"""

from starlette.requests import Request

from app.api.v1.system import auth
from app.core import login_guard
from app.core.config import settings
from app.core.security import create_access_token


def test_login_success(client, admin_user):
    """验证正确账号密码可以登录并拿到令牌。"""
    response = client.post("/api/v1/system/auth/login", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "admin"
    assert "hashed_password" not in body["user"]


def test_login_wrong_password(client, admin_user):
    """验证错误密码会被拒绝。"""
    response = client.post("/api/v1/system/auth/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_me_requires_token(client):
    """验证当前用户接口必须携带令牌。"""
    assert client.get("/api/v1/system/auth/me").status_code == 401


def test_me_returns_current_user(client, auth_headers):
    """验证当前用户接口返回账号、角色和权限信息。"""
    response = client.get("/api/v1/system/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["display_name"] == "管理员"


def test_invalid_token_rejected(client):
    """验证损坏令牌会被拒绝。"""
    response = client.get("/api/v1/system/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401


def test_token_for_missing_user_rejected(client):
    """验证令牌对应用户不存在时会被拒绝。"""
    token = create_access_token(9999)
    response = client.get("/api/v1/system/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_logout_revokes_existing_token(client, auth_headers):
    """验证退出登录后旧令牌立即失效。"""
    assert client.get("/api/v1/system/auth/me", headers=auth_headers).status_code == 200

    assert client.post("/api/v1/system/auth/logout", headers=auth_headers).status_code == 204

    assert client.get("/api/v1/system/auth/me", headers=auth_headers).status_code == 401


def test_password_change_revokes_existing_token(client, auth_headers):
    """验证修改密码后旧令牌立即失效。"""
    me = client.get("/api/v1/system/auth/me", headers=auth_headers).json()
    changed = client.patch(
        f"/api/v1/system/users/{me['id']}",
        json={"password": "newpass123"},
        headers=auth_headers,
    )
    assert changed.status_code == 200, changed.text

    assert client.get("/api/v1/system/auth/me", headers=auth_headers).status_code == 401
    relogin = client.post(
        "/api/v1/system/auth/login",
        json={"username": "admin", "password": "newpass123"},
    )
    assert relogin.status_code == 200, relogin.text


def test_login_is_rate_limited_after_repeated_failures(client, admin_user):
    """验证连续登录失败会触发限流。"""
    for _ in range(5):
        assert client.post(
            "/api/v1/system/auth/login",
            json={"username": "admin", "password": "wrong"},
        ).status_code == 401

    blocked = client.post(
        "/api/v1/system/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


def test_login_ip_limit_survives_username_rotation(client, admin_user, monkeypatch):
    """验证轮换用户名不能绕过同 IP 的登录限流。"""
    monkeypatch.setattr(settings, "login_ip_max_attempts", 3)

    for index in range(3):
        response = client.post(
            "/api/v1/system/auth/login",
            json={"username": f"missing-{index}", "password": "wrong"},
        )
        assert response.status_code == 401

    blocked = client.post(
        "/api/v1/system/auth/login",
        json={"username": "missing-final", "password": "wrong"},
    )
    assert blocked.status_code == 429


def test_login_guard_does_not_track_successful_checks():
    """验证登录守卫不为成功校验累计失败次数。"""
    login_guard.ensure_login_allowed("account:not-failed", 5)

    assert "account:not-failed" not in login_guard._attempts


def test_login_guard_bounds_tracked_keys(monkeypatch):
    """验证登录守卫会限制内部键数量。"""
    monkeypatch.setattr(login_guard, "_MAX_TRACKED_KEYS", 3)

    for index in range(5):
        login_guard.record_login_failure(f"account:user-{index}")

    assert list(login_guard._attempts) == [
        "account:user-2",
        "account:user-3",
        "account:user-4",
    ]


def _request_with_forwarded_for(peer: str, forwarded_for: str | None) -> Request:
    """构造带 X-Forwarded-For 的登录请求。"""
    headers = []
    if forwarded_for:
        headers.append((b"x-forwarded-for", forwarded_for.encode("ascii")))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/v1/system/auth/login",
            "raw_path": b"/api/v1/system/auth/login",
            "query_string": b"",
            "headers": headers,
            "client": (peer, 12345),
            "server": ("testserver", 80),
            "root_path": "",
        }
    )


def test_client_ip_only_trusts_forwarded_headers_from_configured_proxies(monkeypatch):
    """验证只信任配置代理传来的转发头。"""
    monkeypatch.setattr(settings, "trusted_proxy_ips", ["10.0.0.0/8"])

    assert (
        auth._client_ip(_request_with_forwarded_for("203.0.113.9", "198.51.100.7"))
        == "203.0.113.9"
    )


def test_client_ip_skips_trusted_proxy_hops_from_the_right(monkeypatch):
    """验证从右向左跳过可信代理以定位真实客户端 IP。"""
    monkeypatch.setattr(settings, "trusted_proxy_ips", ["10.0.0.0/8"])

    assert (
        auth._client_ip(
            _request_with_forwarded_for("10.0.0.5", "6.6.6.6, 198.51.100.7, 10.0.0.9")
        )
        == "198.51.100.7"
    )
    assert auth._client_ip(_request_with_forwarded_for("10.0.0.5", "10.1.1.1")) == "10.0.0.5"
