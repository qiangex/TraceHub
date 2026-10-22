"""成员管理：新增、改名、停用。"""

API = "/api/v1/users"


def _create(client, headers, username: str, role_ids: list[int] | None = None) -> dict:
    response = client.post(
        API,
        json={
            "username": username,
            "display_name": username,
            "password": "pass1234",
            "role_ids": role_ids or [],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client, username: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_create_then_disable_other_member(client, auth_headers):
    other = _create(client, auth_headers, "lisi")

    disabled = client.patch(f"{API}/{other['id']}", json={"is_active": False}, headers=auth_headers)
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    # 停用后默认列表里看不到，include_inactive 才出来
    assert [user["username"] for user in client.get(API, headers=auth_headers).json()] == ["admin"]
    assert len(client.get(API, params={"include_inactive": True}, headers=auth_headers).json()) == 2


def test_cannot_disable_self(client, auth_headers, admin_user):
    response = client.patch(f"{API}/{admin_user.id}", json={"is_active": False}, headers=auth_headers)

    assert response.status_code == 400
    assert response.json()["detail"] == "不能停用当前登录的账号"


def test_disabled_user_cannot_login(client, auth_headers):
    other = _create(client, auth_headers, "lisi")
    client.patch(f"{API}/{other['id']}", json={"is_active": False}, headers=auth_headers)

    response = client.post("/api/v1/auth/login", json={"username": "lisi", "password": "pass1234"})

    assert response.status_code == 403
    assert response.json()["detail"] == "账号已停用"


def test_member_cannot_touch_other_users(client, auth_headers):
    admin_id = client.get("/api/v1/auth/me", headers=auth_headers).json()["id"]
    member = _create(client, auth_headers, "wangwu")
    member_headers = _login(client, "wangwu", "pass1234")

    # 停别人：直接 403
    assert client.patch(f"{API}/{admin_id}", json={"is_active": False}, headers=member_headers).status_code == 403

    # 改自己：允许，但 role_ids / is_active 会被忽略，改不动
    owned = client.patch(
        f"{API}/{member['id']}",
        json={"display_name": "王五", "is_active": False},
        headers=member_headers,
    )
    assert owned.status_code == 200
    assert owned.json()["display_name"] == "王五"
    assert owned.json()["is_active"] is True


def test_member_cannot_read_other_user_with_empty_patch(client, auth_headers):
    admin_id = client.get("/api/v1/auth/me", headers=auth_headers).json()["id"]
    _create(client, auth_headers, "empty-patch-user")
    member_headers = _login(client, "empty-patch-user", "pass1234")

    response = client.patch(f"{API}/{admin_id}", json={}, headers=member_headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "没有修改用户资料的权限"


def test_user_options_can_include_inactive_members(client, auth_headers):
    user = _create(client, auth_headers, "disabled-option-user")
    disabled = client.patch(f"{API}/{user['id']}", json={"is_active": False}, headers=auth_headers)
    assert disabled.status_code == 200

    active_options = client.get("/api/v1/users/options", headers=auth_headers).json()
    all_options = client.get(
        "/api/v1/users/options",
        params={"include_inactive": True},
        headers=auth_headers,
    ).json()

    assert user["id"] not in {item["id"] for item in active_options}
    assert any(item["id"] == user["id"] and item["is_active"] is False for item in all_options)
