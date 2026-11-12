"""测试共用工厂：登录、部门与用户。"""

DEFAULT_PASSWORD = "pass1234"


def login(client, username: str, password: str = DEFAULT_PASSWORD) -> dict[str, str]:
    """登录并返回可直接用于请求的认证头。"""
    response = client.post("/api/v1/system/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_dept(client, headers, name: str, parent_id: int | None = None) -> dict:
    """创建部门，供数据范围和组织结构用例复用。"""
    response = client.post(
        "/api/v1/system/depts",
        json={"dept_name": name, "parent_id": parent_id, "order_num": 0, "status": "0"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_user(
    client,
    headers,
    username: str,
    role_ids: list[int] | None = None,
    dept_id: int | None = None,
) -> dict:
    """创建可登录用户，默认不带角色。"""
    response = client.post(
        "/api/v1/system/users",
        json={
            "username": username,
            "display_name": username,
            "password": DEFAULT_PASSWORD,
            "role_ids": role_ids or [],
            "dept_id": dept_id,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()
