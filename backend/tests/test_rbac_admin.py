"""部门、角色、菜单与 RBAC 权限行为。"""

import re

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


def _create_role(client, headers, role_name: str, menu_ids: list[int] | None = None) -> dict:
    response = client.post(
        "/api/v1/roles",
        json={
            "role_name": role_name,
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
    role = response.json()
    assert re.fullmatch(r"[a-z]{5,6}", role["role_key"])
    return role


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

    role_keys = {first["role_key"], second["role_key"]}
    assert {role["role_key"] for role in user["roles"]} == role_keys

    headers = _login(client, "multi-role")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert set(me.json()["role_keys"]) == role_keys
    assert me.json()["permissions"] == []


def test_role_key_is_generated_and_cannot_be_changed(client, auth_headers):
    role = _create_role(client, auth_headers, "自动权限字符")

    response = client.patch(
        f"/api/v1/roles/{role['id']}",
        json={"role_key": "manual"},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_custom_permission_allows_only_assigned_api(client, auth_headers, db_session):
    role_list_menu = Menu(
        menu_name="角色查看",
        menu_type="F",
        perms="system:role:list",
        status="0",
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


def test_only_builtin_admin_role_is_protected(client, auth_headers, db_session, admin_user):
    admin_role = admin_user.roles[0]
    response = client.delete(f"/api/v1/roles/{admin_role.id}", headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "超级管理员角色不能删除"

    builtin_role = Role(
        role_name="普通内置角色",
        role_key="builtin_test",
        role_sort=99,
        data_scope="1",
        status="0",
        is_builtin=True,
    )
    editable_menu = Menu(
        menu_name="普通菜单",
        menu_type="F",
        perms="system:builtin:test",
        status="0",
    )
    db_session.add_all([builtin_role, editable_menu])
    db_session.commit()
    db_session.refresh(builtin_role)
    db_session.refresh(editable_menu)

    assert client.delete(f"/api/v1/roles/{builtin_role.id}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/v1/menus/{editable_menu.id}", headers=auth_headers).status_code == 204


def test_role_menu_assignment_persists_and_updates_permissions(client, auth_headers, db_session):
    role_menu = Menu(
        menu_name="角色查看",
        menu_type="F",
        perms="system:role:list",
        status="0",
    )
    menu_tree = Menu(
        menu_name="菜单查看",
        menu_type="F",
        perms="system:menu:list",
        status="0",
    )
    db_session.add_all([role_menu, menu_tree])
    db_session.commit()
    db_session.refresh(role_menu)
    db_session.refresh(menu_tree)

    role = _create_role(client, auth_headers, "menu_auditor", [role_menu.id])
    _create_user(client, auth_headers, "menu-auditor", [role["id"]])
    headers = _login(client, "menu-auditor")

    assert client.get("/api/v1/roles", headers=headers).status_code == 200
    assert client.get("/api/v1/menus/tree", headers=headers).status_code == 403

    response = client.put(
        f"/api/v1/roles/{role['id']}/menus",
        json={"menu_ids": [menu_tree.id]},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["menu_ids"] == [menu_tree.id]

    detail = client.get(f"/api/v1/roles/{role['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["menu_ids"] == [menu_tree.id]

    db_session.expire_all()
    assert client.get("/api/v1/roles", headers=headers).status_code == 403
    assert client.get("/api/v1/menus/tree", headers=headers).status_code == 200


def test_role_users_can_be_assigned_and_unassigned(client, auth_headers):
    role = _create_role(client, auth_headers, "role_members")
    first = _create_user(client, auth_headers, "role-member-a", [])
    second = _create_user(client, auth_headers, "role-member-b", [])
    endpoint = f"/api/v1/roles/{role['id']}/users"

    candidates = client.get(f"/api/v1/roles/{role['id']}/user-options", headers=auth_headers)
    assert candidates.status_code == 200
    assert {"role-member-a", "role-member-b"} <= {user["username"] for user in candidates.json()}

    response = client.put(endpoint, json={"user_ids": [first["id"], second["id"]]}, headers=auth_headers)
    assert response.status_code == 200, response.text
    assert {user["username"] for user in response.json()} == {"role-member-a", "role-member-b"}

    response = client.put(endpoint, json={"user_ids": [second["id"]]}, headers=auth_headers)
    assert response.status_code == 200, response.text
    assert [user["username"] for user in response.json()] == ["role-member-b"]

    assigned = client.get(endpoint, headers=auth_headers)
    assert assigned.status_code == 200
    assert [user["username"] for user in assigned.json()] == ["role-member-b"]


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
    assert response.json()["detail"] == "页面菜单必须关联已注册页面"


def test_menu_page_cannot_bind_a_directory_route(client, auth_headers):
    response = client.post(
        "/api/v1/menus",
        json={
            "menu_name": "目录伪装页面",
            "menu_type": "C",
            "route_name": "records",
            "path": "/records",
            "status": "0",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "页面菜单必须关联已注册页面"


def test_system_management_routes_use_system_namespace(client, auth_headers):
    response = client.get("/api/v1/menus/routes", headers=auth_headers)
    assert response.status_code == 200

    routes = response.json()
    assert routes["sys"]["path"] == "/system"
    assert routes["sys_dept"]["path"] == "/system/dept"
    assert routes["sys_role"]["component"] == "views/system/role/index.vue"
    assert not any(route_name.startswith("settings") for route_name in routes)
    assert not any(route_name.startswith("system") for route_name in routes)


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


def test_cascade_delete_removes_selected_menu_subtree(client, auth_headers):
    parent = client.post(
        "/api/v1/menus",
        json={"menu_name": "临时目录", "menu_type": "M", "path": "/temporary", "status": "0"},
        headers=auth_headers,
    )
    assert parent.status_code == 201, parent.text

    child = client.post(
        "/api/v1/menus",
        json={
            "menu_name": "临时按钮",
            "menu_type": "F",
            "parent_id": parent.json()["id"],
            "perms": "system:temporary:test",
            "status": "0",
        },
        headers=auth_headers,
    )
    assert child.status_code == 201, child.text
    role = _create_role(client, auth_headers, "cascade_delete_role", [child.json()["id"]])

    response = client.post(
        "/api/v1/menus/cascade-delete",
        json={"menu_ids": [parent.json()["id"]]},
        headers=auth_headers,
    )
    assert response.status_code == 204, response.text

    tree = client.get("/api/v1/menus/tree", headers=auth_headers)
    assert tree.status_code == 200
    assert not any(node["menu_name"] == "临时目录" for node in tree.json())

    role_detail = client.get(f"/api/v1/roles/{role['id']}", headers=auth_headers)
    assert role_detail.status_code == 200
    assert role_detail.json()["menu_ids"] == []


def test_removing_assigned_roles_revokes_permissions(client, auth_headers, db_session):
    role_list_menu = Menu(
        menu_name="角色查看",
        menu_type="F",
        perms="system:role:list",
        status="0",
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
