"""部门、角色、菜单与 RBAC 权限行为。"""

from app.models import Menu, Role
from app.schemas.menu import MenuCreate
from app.services import user_service


def _create_dept(client, headers, name: str, parent_id: int | None = None) -> dict:
    response = client.post(
        "/api/v1/depts",
        json={"dept_name": name, "parent_id": parent_id, "order_num": 0, "status": "0"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_role(client, headers, role_key: str, menu_ids: list[int] | None = None) -> dict:
    response = client.post(
        "/api/v1/roles",
        json={
            "role_name": role_key,
            "role_key": role_key,
            "role_sort": 10,
            "data_scope": "1",
            "menu_check_strictly": True,
            "dept_check_strictly": True,
            "status": "0",
            "menu_ids": menu_ids or [],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_user(client, headers, username: str, role_ids: list[int], dept_id: int | None = None) -> dict:
    response = client.post(
        "/api/v1/users",
        json={
            "username": username,
            "display_name": username,
            "password": "pass1234",
            "role_ids": role_ids,
            "dept_id": dept_id,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client, username: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": "pass1234"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_dept_tree_cycle_and_delete_guards(client, auth_headers):
    root = _create_dept(client, auth_headers, "研发中心")
    child = _create_dept(client, auth_headers, "平台组", root["id"])

    cycle = client.patch(
        f"/api/v1/depts/{root['id']}",
        json={"parent_id": child["id"]},
        headers=auth_headers,
    )
    assert cycle.status_code == 400
    assert cycle.json()["detail"] == "上级部门不能是当前部门或其子部门"

    has_child = client.delete(f"/api/v1/depts/{root['id']}", headers=auth_headers)
    assert has_child.status_code == 400

    member_role = _create_role(client, auth_headers, "dept_member")
    _create_user(client, auth_headers, "dept-user", [member_role["id"]], child["id"])
    has_user = client.delete(f"/api/v1/depts/{child['id']}", headers=auth_headers)
    assert has_user.status_code == 400

    tree = client.get("/api/v1/depts/tree", headers=auth_headers)
    assert tree.status_code == 200
    assert tree.json()[0]["children"][0]["dept_name"] == "平台组"


def test_user_can_have_multiple_roles_and_me_returns_rbac(client, auth_headers):
    first = _create_role(client, auth_headers, "developer")
    second = _create_role(client, auth_headers, "reviewer")
    user = _create_user(client, auth_headers, "multi-role", [first["id"], second["id"]])

    assert {role["role_key"] for role in user["roles"]} == {"developer", "reviewer"}

    headers = _login(client, "multi-role")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert set(me.json()["role_keys"]) == {"developer", "reviewer"}
    assert me.json()["permissions"] == []


def test_custom_permission_allows_only_assigned_api(client, auth_headers, db_session):
    role_list_menu = Menu(
        menu_name="角色查看",
        menu_type="F",
        perms="system:role:list",
        status="0",
        is_builtin=False,
    )
    db_session.add(role_list_menu)
    db_session.commit()
    db_session.refresh(role_list_menu)

    role = _create_role(client, auth_headers, "role_auditor", [role_list_menu.id])
    _create_user(client, auth_headers, "auditor", [role["id"]])
    headers = _login(client, "auditor")

    assert client.get("/api/v1/roles", headers=headers).status_code == 200
    assert client.get("/api/v1/menus/tree", headers=headers).status_code == 403
    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["permissions"] == ["system:role:list"]


def test_builtin_role_and_menu_cannot_be_deleted(client, auth_headers, db_session):
    builtin_role = Role(
        role_name="内置角色",
        role_key="builtin_test",
        role_sort=99,
        data_scope="1",
        status="0",
        is_builtin=True,
    )
    builtin_menu = Menu(
        menu_name="内置菜单",
        menu_type="F",
        perms="system:builtin:test",
        status="0",
        is_builtin=True,
    )
    db_session.add_all([builtin_role, builtin_menu])
    db_session.commit()
    db_session.refresh(builtin_role)
    db_session.refresh(builtin_menu)

    assert client.delete(f"/api/v1/roles/{builtin_role.id}", headers=auth_headers).status_code == 400
    assert client.delete(f"/api/v1/menus/{builtin_menu.id}", headers=auth_headers).status_code == 400


def test_menu_page_must_use_registered_static_route(client, auth_headers):
    response = client.post(
        "/api/v1/menus",
        json=MenuCreate(
            menu_name="伪造页面",
            menu_type="C",
            route_name="not-registered",
            status="0",
        ).model_dump(),
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "页面菜单必须关联已注册的静态路由"


def test_button_menu_cannot_be_parent(client, auth_headers):
    button = client.post(
        "/api/v1/menus",
        json={
            "menu_name": "按钮",
            "menu_type": "F",
            "perms": "system:test:button",
            "status": "0",
        },
        headers=auth_headers,
    )
    assert button.status_code == 201, button.text

    response = client.post(
        "/api/v1/menus",
        json={"menu_name": "子菜单", "menu_type": "M", "parent_id": button.json()["id"], "status": "0"},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "按钮菜单不能作为上级菜单"


def test_removing_assigned_roles_revokes_permissions(client, auth_headers, db_session):
    role_list_menu = Menu(
        menu_name="角色查看",
        menu_type="F",
        perms="system:role:list",
        status="0",
        is_builtin=False,
    )
    db_session.add(role_list_menu)
    db_session.commit()
    db_session.refresh(role_list_menu)

    role = _create_role(client, auth_headers, "temporary_auditor", [role_list_menu.id])
    user = _create_user(client, auth_headers, "former-auditor", [role["id"]])
    headers = _login(client, "former-auditor")
    assert client.get("/api/v1/roles", headers=headers).status_code == 200

    response = client.patch(
        f"/api/v1/users/{user['id']}",
        json={"role_ids": []},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["roles"] == []
    assert client.get("/api/v1/roles", headers=headers).status_code == 403


def test_disabled_admin_role_does_not_count_as_an_active_admin(db_session, admin_user):
    admin_user.roles[0].status = "1"
    db_session.commit()

    assert user_service._count_other_active_admins(db_session, admin_user.id) == 0


def test_deleting_user_keeps_last_admin(client, db_session, auth_headers, admin_user):
    response = client.delete(f"/api/v1/users/{admin_user.id}", headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "不能删除当前登录的账号"

    assert db_session.get(type(admin_user), admin_user.id) is not None
