"""部门、角色、菜单与 RBAC 权限行为。"""

import re

import pytest
from factories import create_dept as _create_dept
from factories import create_user as _create_user
from factories import login as _login
from sqlalchemy import select

from app.db.base import utcnow
from app.models import Dept, Menu, OpsUnit, Role, User
from app.schemas.system.menu import MenuCreate
from app.services.system import menu as menu_service


@pytest.mark.parametrize("is_recycled", [False, True])
def test_dept_with_ops_unit_cannot_be_deleted(
    client,
    auth_headers,
    db_session,
    is_recycled,
):
    """部门仍被活动或回收站单位引用时返回业务错误并保留数据。"""
    dept = _create_dept(client, auth_headers, "仅有关联单位的部门")
    unit = OpsUnit(name="关联单位", dept_id=dept["id"], deleted_at=utcnow() if is_recycled else None)
    db_session.add(unit)
    db_session.commit()
    response = client.delete(f"/api/v1/system/depts/{dept['id']}", headers=auth_headers)
    assert response.status_code == 400, response.text
    assert "运维单位" in response.json()["detail"]
    assert db_session.get(Dept, dept["id"]) is not None
    empty = _create_dept(client, auth_headers, "无引用的部门")
    assert client.delete(f"/api/v1/system/depts/{empty['id']}", headers=auth_headers).is_success


def _create_role(client, headers, role_name: str, menu_ids: list[int] | None = None) -> dict:
    """创建带指定菜单和数据范围的测试角色。"""
    response = client.post(
        "/api/v1/system/roles",
        json={
            "role_name": role_name,
            "role_sort": 10,
            "status": "0",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    role = response.json()
    assert re.fullmatch(r"[a-z]{5,6}", role["role_key"])
    assert role["menu_ids"] == []
    if menu_ids:
        assigned = _assign_permissions(client, headers, role["id"], menu_ids)
        assert assigned.status_code == 200, assigned.text
        role = assigned.json()
    return role


def _assign_permissions(client, headers, role_id: int, menu_ids: list[int], **overrides):
    """给角色分配菜单和按钮权限。"""
    payload = {
        "data_scope": "1",
        "menu_check_strictly": True,
        "dept_check_strictly": True,
        "menu_ids": menu_ids,
        "dept_ids": [],
        **overrides,
    }
    return client.put(f"/api/v1/system/roles/{role_id}/permissions", json=payload, headers=headers)


def _menu_option_ids(nodes: list[dict]) -> set[int]:
    """收集菜单选项树中的编号。"""
    result: set[int] = set()
    stack = list(nodes)
    while stack:
        node = stack.pop()
        result.add(node["id"])
        stack.extend(node["children"])
    return result


def test_dept_tree_cycle_and_delete_guards(client, auth_headers):
    """验证部门树会阻止循环、删除有子节点部门和仍被引用的部门。"""
    root = _create_dept(client, auth_headers, "研发中心")
    child = _create_dept(client, auth_headers, "平台组", root["id"])

    cycle = client.patch(
        f"/api/v1/system/depts/{root['id']}",
        json={"parent_id": child["id"]},
        headers=auth_headers,
    )
    assert cycle.status_code == 400
    assert cycle.json()["detail"] == "上级部门不能是当前部门或其子部门"

    has_child = client.delete(f"/api/v1/system/depts/{root['id']}", headers=auth_headers)
    assert has_child.status_code == 400

    member_role = _create_role(client, auth_headers, "dept_member")
    _create_user(client, auth_headers, "dept-user", [member_role["id"]], child["id"])
    has_user = client.delete(f"/api/v1/system/depts/{child['id']}", headers=auth_headers)
    assert has_user.status_code == 400

    tree = client.get("/api/v1/system/depts/tree", headers=auth_headers)
    assert tree.status_code == 200
    root_node = next(node for node in tree.json() if node["id"] == root["id"])
    assert root_node["children"][0]["dept_name"] == "平台组"


def test_moving_root_dept_updates_only_its_own_subtree(client, auth_headers, db_session):
    """验证移动根部门只更新自身子树的祖先链。"""
    target = _create_dept(client, auth_headers, "目标中心")
    source = _create_dept(client, auth_headers, "迁移中心")
    child = _create_dept(client, auth_headers, "迁移子部门", source["id"])
    grandchild = _create_dept(client, auth_headers, "迁移孙部门", child["id"])
    sibling = _create_dept(client, auth_headers, "目标直属部门", target["id"])

    response = client.patch(
        f"/api/v1/system/depts/{source['id']}",
        json={"parent_id": target["id"]},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text

    db_session.expire_all()
    assert db_session.get(Dept, source["id"]).ancestors == f"0,{target['id']}"
    assert db_session.get(Dept, child["id"]).ancestors == f"0,{target['id']},{source['id']}"
    assert (
        db_session.get(Dept, grandchild["id"]).ancestors
        == f"0,{target['id']},{source['id']},{child['id']}"
    )
    assert db_session.get(Dept, sibling["id"]).ancestors == f"0,{target['id']}"


def test_deleting_department_leader_clears_reference(client, auth_headers, db_session):
    """验证删除部门负责人账号会清空部门引用。"""
    leader = _create_user(client, auth_headers, "dept-leader", [])
    dept = _create_dept(client, auth_headers, "负责人测试部门")
    assigned = client.patch(
        f"/api/v1/system/depts/{dept['id']}",
        json={"leader_id": leader["id"]},
        headers=auth_headers,
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["leader_id"] == leader["id"]

    deleted = client.delete(f"/api/v1/system/users/{leader['id']}", headers=auth_headers)
    assert deleted.status_code == 204, deleted.text

    db_session.expire_all()
    assert db_session.get(Dept, dept["id"]).leader_id is None


def test_department_options_keep_disabled_nodes_and_hierarchy(client, auth_headers):
    """验证部门选项保留停用节点和层级。"""
    root = _create_dept(client, auth_headers, "选项根部门")
    child = _create_dept(client, auth_headers, "停用子部门", root["id"])
    disabled = client.patch(
        f"/api/v1/system/depts/{child['id']}",
        json={"status": "1"},
        headers=auth_headers,
    )
    assert disabled.status_code == 200, disabled.text

    options = client.get("/api/v1/system/depts/options", headers=auth_headers)
    assert options.status_code == 200
    root_option = next(item for item in options.json() if item["id"] == root["id"])
    assert root_option["children"][0]["id"] == child["id"]
    assert root_option["children"][0]["status"] == "1"


def test_user_can_have_multiple_roles_and_me_returns_rbac(client, auth_headers):
    """验证用户可拥有多角色且当前用户接口返回合并后的 RBAC。"""
    first = _create_role(client, auth_headers, "developer")
    second = _create_role(client, auth_headers, "reviewer")
    user = _create_user(client, auth_headers, "multi-role", [first["id"], second["id"]])

    role_keys = {first["role_key"], second["role_key"]}
    assert {role["role_key"] for role in user["roles"]} == role_keys

    headers = _login(client, "multi-role")
    me = client.get("/api/v1/system/auth/me", headers=headers)
    assert me.status_code == 200
    assert set(me.json()["role_keys"]) == role_keys
    assert me.json()["permissions"] == []


def test_user_create_respects_initial_active_status(client, auth_headers):
    """验证创建用户时尊重初始启用状态。"""
    response = client.post(
        "/api/v1/system/users",
        json={
            "username": "inactive-on-create",
            "display_name": "创建即停用",
            "password": "pass1234",
            "role_ids": [],
            "is_active": False,
        },
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["is_active"] is False

    login = client.post(
        "/api/v1/system/auth/login",
        json={"username": "inactive-on-create", "password": "pass1234"},
    )
    assert login.status_code == 403


def test_role_key_is_generated_and_cannot_be_changed(client, auth_headers):
    """验证角色标识自动生成且不可修改。"""
    role = _create_role(client, auth_headers, "自动权限字符")

    response = client.patch(
        f"/api/v1/system/roles/{role['id']}",
        json={"role_key": "manual"},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_role_create_cannot_carry_permissions(client, auth_headers, db_session):
    """验证创建角色请求不能直接携带权限。"""
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()

    response = client.post(
        "/api/v1/system/roles",
        json={
            "role_name": "夹带权限",
            "role_sort": 10,
            "status": "0",
            "menu_ids": [role_menu.id],
        },
        headers=auth_headers,
    )
    assert response.status_code == 422

    created = _create_role(client, auth_headers, "纯角色基础信息")
    assert created["menu_ids"] == []


def test_button_permission_does_not_grant_page_api(client, auth_headers, db_session):
    """验证只有按钮权限不能访问页面接口。"""
    role_edit_button = Menu(
        menu_name="角色修改",
        menu_type="F",
        perms="system:role:edit",
        status="0",
    )
    db_session.add(role_edit_button)
    db_session.commit()
    db_session.refresh(role_edit_button)

    role = _create_role(client, auth_headers, "role_editor", [role_edit_button.id])
    _create_user(client, auth_headers, "role-editor", [role["id"]])
    headers = _login(client, "role-editor")

    assert client.get("/api/v1/system/roles", headers=headers).status_code == 403
    me = client.get("/api/v1/system/auth/me", headers=headers).json()
    assert me["permissions"] == ["system:role:edit"]

    target = _create_role(client, auth_headers, "target_editable")
    denied = client.patch(
        f"/api/v1/system/roles/{target['id']}",
        json={"role_name": "越权改名"},
        headers=headers,
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "没有访问该功能的菜单权限"

    role_page = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    assigned = _assign_permissions(client, auth_headers, role["id"], [role_page.id, role_edit_button.id])
    assert assigned.status_code == 200, assigned.text
    assert client.get("/api/v1/system/roles", headers=headers).status_code == 200
    assert client.patch(
        f"/api/v1/system/roles/{target['id']}",
        json={"role_name": "有页面后改名"},
        headers=headers,
    ).status_code == 200


def test_role_editor_cannot_grant_pages_outside_own_menu_access(
    client,
    auth_headers,
    db_session,
):
    """验证角色编辑者不能授予自己无权访问的页面。"""
    role_page = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    user_page = db_session.execute(select(Menu).where(Menu.route_name == "sys_user")).scalar_one()
    assign_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:assign")
    ).scalar_one()
    member_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:member")
    ).scalar_one()

    operator_role = _create_role(
        client,
        auth_headers,
        "role_editor_limited",
        [role_page.id, assign_button.id, member_button.id],
    )
    _create_user(client, auth_headers, "role-editor-limited", [operator_role["id"]])
    operator_headers = _login(client, "role-editor-limited")

    target = _create_role(client, auth_headers, "target_role_limited")
    denied_configure = _assign_permissions(
        client,
        operator_headers,
        target["id"],
        [user_page.id],
    )
    assert denied_configure.status_code == 403
    assert denied_configure.json()["detail"] == "不能授予超出自身页面权限的角色"

    user_reader = _create_role(client, auth_headers, "user_reader_limited", [user_page.id])
    denied_assign = client.put(
        f"/api/v1/system/roles/{user_reader['id']}/users",
        json={"user_ids": [db_session.execute(select(User.id).limit(1)).scalar_one()]},
        headers=operator_headers,
    )
    assert denied_assign.status_code == 403
    assert denied_assign.json()["detail"] == "不能授予超出自身页面权限的角色"


def test_user_edit_button_without_page_cannot_manage_others(client, auth_headers, db_session):
    """验证只有用户编辑按钮但无页面权限时不能管理他人。"""
    user_edit_button = Menu(
        menu_name="用户修改",
        menu_type="F",
        perms="system:user:edit",
        status="0",
    )
    db_session.add(user_edit_button)
    db_session.commit()
    db_session.refresh(user_edit_button)

    role = _create_role(client, auth_headers, "orphan_user_editor", [user_edit_button.id])
    operator = _create_user(client, auth_headers, "orphan-user-editor", [role["id"]])
    headers = _login(client, "orphan-user-editor")

    response = client.patch(
        f"/api/v1/system/users/{operator['id']}",
        json={"display_name": "只能改自己"},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    admin_id = client.get("/api/v1/system/auth/me", headers=auth_headers).json()["id"]
    denied = client.patch(
        f"/api/v1/system/users/{admin_id}",
        json={"display_name": "越权修改"},
        headers=headers,
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "没有修改用户资料的权限"


def test_current_user_returns_assigned_menu_route_keys(client, auth_headers, db_session):
    """验证当前用户接口返回已分配菜单路由键。"""
    system_directory = Menu(
        menu_name="系统管理",
        menu_type="M",
        status="0",
    )
    db_session.add(system_directory)
    db_session.commit()
    db_session.refresh(system_directory)
    dept_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_dept")).scalar_one()
    disabled_menu = Menu(
        menu_name="停用页面",
        route_name="disabled_test",
        menu_type="C",
        status="1",
    )
    db_session.add(disabled_menu)
    dept_menu.parent_id = system_directory.id
    dept_menu.menu_name = "部门管理"
    dept_menu.icon = "mdi:office-building-outline"
    dept_menu.visible = "1"
    dept_menu.is_cache = "N"
    dept_menu.active_menu = "sys_user"
    db_session.commit()
    db_session.refresh(dept_menu)
    db_session.refresh(disabled_menu)

    role = _create_role(client, auth_headers, "dept_viewer", [dept_menu.id, disabled_menu.id])
    _create_user(client, auth_headers, "dept-viewer", [role["id"]])
    headers = _login(client, "dept-viewer")

    me = client.get("/api/v1/system/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["menu_route_keys"] == ["sys_dept"]
    assert me.json()["menu_routes"] == [
        {
            "route_key": "sys_dept",
            "menu_name": "部门管理",
            "order_num": 0,
            "visible": "1",
            "icon": "mdi:office-building-outline",
            "active_menu": "sys_user",
            "query_param": None,
            "is_cache": "N",
        }
    ]
    role_detail = client.get(f"/api/v1/system/roles/{role['id']}", headers=auth_headers)
    assert role_detail.status_code == 200
    assert role_detail.json()["menu_ids"] == sorted(
        [system_directory.id, dept_menu.id, disabled_menu.id]
    )


def test_menu_access_guards_business_apis(client, auth_headers, db_session):
    """验证菜单权限守卫会保护业务接口。"""
    system_directory = db_session.execute(
        select(Menu).where(Menu.path == "/system", Menu.menu_type == "M")
    ).scalar_one()
    dept_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_dept")).scalar_one()
    ledger_menu = db_session.execute(select(Menu).where(Menu.route_name == "ledger_items")).scalar_one()
    dept_menu.parent_id = system_directory.id
    db_session.commit()

    role = _create_role(client, auth_headers, "dept_only", [dept_menu.id])
    _create_user(client, auth_headers, "dept-only", [role["id"]])
    headers = _login(client, "dept-only")

    me = client.get("/api/v1/system/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["menu_route_keys"] == ["sys_dept"]
    assert {menu["route_key"] for menu in me.json()["menu_routes"]} == {"sys", "sys_dept"}

    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 200
    assert client.get("/api/v1/ledger/items", headers=headers).status_code == 403
    assert client.get("/api/v1/ledger/projects", headers=headers).status_code == 403
    assert client.get("/api/v1/ledger/reminders", headers=headers).status_code == 403

    assigned = _assign_permissions(client, auth_headers, role["id"], [ledger_menu.id])
    assert assigned.status_code == 200, assigned.text

    assert client.get("/api/v1/ledger/items", headers=headers).status_code == 200
    assert client.get("/api/v1/ledger/projects", headers=headers).status_code == 200


def test_directory_grant_does_not_grant_child_page_or_api(client, auth_headers, db_session):
    """验证授予目录不会自动授予子页面或接口。"""
    system_directory = db_session.execute(
        select(Menu).where(Menu.path == "/system", Menu.menu_type == "M")
    ).scalar_one()
    role = _create_role(client, auth_headers, "directory_only", [system_directory.id])
    _create_user(client, auth_headers, "directory-only", [role["id"]])
    headers = _login(client, "directory-only")

    me = client.get("/api/v1/system/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["menu_route_keys"] == []
    assert me.json()["permissions"] == []
    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 403


def test_disabled_menu_parent_revokes_children(client, auth_headers, db_session):
    """验证停用父菜单会撤销页面和按钮权限。"""
    system_directory = db_session.execute(
        select(Menu).where(Menu.path == "/system", Menu.menu_type == "M")
    ).scalar_one()
    dept_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_dept")).scalar_one()
    add_button = db_session.execute(select(Menu).where(Menu.perms == "system:dept:add")).scalar_one()
    dept_menu.parent_id = system_directory.id
    add_button.parent_id = dept_menu.id
    db_session.commit()

    role = _create_role(client, auth_headers, "dept_operator", [dept_menu.id, add_button.id])
    _create_user(client, auth_headers, "dept-operator", [role["id"]])
    headers = _login(client, "dept-operator")

    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 200
    assert client.post(
        "/api/v1/system/depts",
        json={"dept_name": "按钮权限部门", "order_num": 0, "status": "0"},
        headers=headers,
    ).status_code == 201

    dept_menu.status = "1"
    db_session.commit()
    me = client.get("/api/v1/system/auth/me", headers=headers).json()
    assert me["menu_route_keys"] == []
    assert "system:dept:add" not in me["permissions"]
    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 403

    dept_menu.status = "0"
    system_directory.status = "1"
    db_session.commit()
    me = client.get("/api/v1/system/auth/me", headers=headers).json()
    assert me["menu_route_keys"] == []
    assert "system:dept:add" not in me["permissions"]
    assert client.post(
        "/api/v1/system/depts",
        json={"dept_name": "父目录停用部门", "order_num": 0, "status": "0"},
        headers=headers,
    ).status_code == 403


def test_unassigned_menu_parent_revokes_child_permission(client, auth_headers, db_session):
    """验证未分配父菜单会撤销子菜单权限。"""
    dept_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_dept")).scalar_one()
    add_button = Menu(
        menu_name="部门新增",
        menu_type="F",
        perms="system:dept:add",
        status="0",
        parent_id=dept_menu.id,
    )
    db_session.add(add_button)
    db_session.commit()
    db_session.refresh(add_button)

    role = _create_role(client, auth_headers, "orphan_button", [dept_menu.id, add_button.id])
    _create_user(client, auth_headers, "orphan-button", [role["id"]])
    headers = _login(client, "orphan-button")

    assert client.post(
        "/api/v1/system/depts",
        json={"dept_name": "独立按钮部门", "order_num": 0, "status": "0"},
        headers=headers,
    ).status_code == 201

    parent = Menu(menu_name="部门管理", menu_type="C", status="0")
    db_session.add(parent)
    db_session.commit()
    db_session.refresh(parent)
    add_button.parent_id = parent.id
    db_session.commit()

    me = client.get("/api/v1/system/auth/me", headers=headers).json()
    assert "system:dept:add" not in me["permissions"]
    assert client.post(
        "/api/v1/system/depts",
        json={"dept_name": "未授权父菜单部门", "order_num": 0, "status": "0"},
        headers=headers,
    ).status_code == 403


def test_read_only_menus_block_record_writes(
    client,
    auth_headers,
    db_session,
    project,
):
    """验证只读记录菜单不能写报工和附件。"""
    search_menu = db_session.execute(select(Menu).where(Menu.route_name == "search")).scalar_one()
    role = _create_role(client, auth_headers, "record_reader", [search_menu.id])
    user = _create_user(client, auth_headers, "record-reader", [role["id"]])
    headers = _login(client, "record-reader")

    item = client.post(
        "/api/v1/ledger/items",
        json={"title": "只读记录", "type": "requirement", "project_id": project.id},
        headers=auth_headers,
    ).json()
    assert client.get("/api/v1/ledger/items", headers=headers).status_code == 200
    assert client.get(f"/api/v1/ledger/items/{item['id']}", headers=headers).status_code == 200
    assert client.post(
        "/api/v1/ledger/worklogs",
        json={"item_id": item["id"], "work_date": "2026-04-11", "days": 1},
        headers=headers,
    ).status_code == 403
    assert client.post(
        f"/api/v1/ledger/items/{item['id']}/attachments",
        files={"file": ("note.txt", b"read only", "text/plain")},
        headers=headers,
    ).status_code == 403
    assert user["id"] in {entry["id"] for entry in client.get("/api/v1/system/users/options", headers=headers).json()}


def test_page_menu_without_button_permission_cannot_write(
    client,
    auth_headers,
    db_session,
):
    """验证只有页面菜单没有按钮权限时不能写入。"""
    ledger_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "ledger_items")
    ).scalar_one()
    add_button = db_session.execute(
        select(Menu).where(Menu.perms == "ledger:item:add")
    ).scalar_one()
    role = _create_role(client, auth_headers, "ledger_page_only", [ledger_menu.id])
    _create_user(client, auth_headers, "ledger-page-only", [role["id"]])
    headers = _login(client, "ledger-page-only")

    denied = client.post("/api/v1/ledger/items", json={"title": "没有按钮权限"}, headers=headers)
    assert denied.status_code == 403
    assert denied.json()["detail"] == "没有访问该功能的权限"

    _assign_permissions(client, auth_headers, role["id"], [ledger_menu.id, add_button.id])
    allowed = client.post("/api/v1/ledger/items", json={"title": "有按钮权限"}, headers=headers)
    assert allowed.status_code == 201, allowed.text


def test_non_admin_cannot_manage_admin_account(
    client,
    auth_headers,
    db_session,
    admin_user,
):
    """验证非管理员不能管理管理员角色或重置管理员密码。"""
    user_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_user")).scalar_one()
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    member_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:member")
    ).scalar_one()
    assign_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:assign")
    ).scalar_one()
    user_edit_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:user:edit")
    ).scalar_one()

    role = _create_role(
        client,
        auth_headers,
        "bounded_admin",
        [user_menu.id, role_menu.id, member_button.id, assign_button.id, user_edit_button.id],
    )
    operator = _create_user(client, auth_headers, "bounded-admin", [role["id"]])
    headers = _login(client, "bounded-admin")

    assigned = client.put(
        f"/api/v1/system/roles/{admin_user.roles[0].id}/users",
        json={"user_ids": [admin_user.id, operator["id"]]},
        headers=headers,
    )
    assert assigned.status_code == 403
    assert assigned.json()["detail"] == "只有内置管理员可以分配系统管理员角色"

    changed = client.put(
        f"/api/v1/system/roles/{admin_user.roles[0].id}/permissions",
        json={
            "data_scope": "5",
            "menu_check_strictly": True,
            "dept_check_strictly": True,
            "menu_ids": [],
            "dept_ids": [],
        },
        headers=headers,
    )
    assert changed.status_code == 400
    assert changed.json()["detail"] == "系统管理员角色权限由系统维护，不能修改"

    reset = client.patch(
        f"/api/v1/system/users/{admin_user.id}",
        json={"password": "attacker-chosen"},
        headers=headers,
    )
    assert reset.status_code == 403
    assert reset.json()["detail"] == "内置管理员密码只能由本人修改"

    own_roles = client.patch(
        f"/api/v1/system/users/{operator['id']}",
        json={"role_ids": []},
        headers=headers,
    )
    assert own_roles.status_code == 400
    assert own_roles.json()["detail"] == "不能修改自己的角色"


def test_operator_cannot_manage_higher_privileges(
    client,
    auth_headers,
    db_session,
):
    """验证操作者不能管理权限高于自己的用户或角色。"""
    user_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_user")).scalar_one()
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    ledger_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "ledger_items")
    ).scalar_one()
    buttons = {
        permission: db_session.execute(
            select(Menu).where(Menu.perms == permission, Menu.menu_type == "F")
        ).scalar_one()
        for permission in (
            "system:user:edit",
            "system:user:remove",
            "system:role:edit",
            "system:role:remove",
            "ledger:item:add",
        )
    }

    higher_role = _create_role(
        client,
        auth_headers,
        "higher_privilege_role",
        [ledger_menu.id, buttons["ledger:item:add"].id],
    )
    target = _create_user(client, auth_headers, "higher-privilege-user", [higher_role["id"]])

    operator_role = _create_role(
        client,
        auth_headers,
        "bounded_account_admin",
        [
            user_menu.id,
            role_menu.id,
            buttons["system:user:edit"].id,
            buttons["system:user:remove"].id,
            buttons["system:role:edit"].id,
            buttons["system:role:remove"].id,
        ],
    )
    _create_user(client, auth_headers, "bounded-account-admin", [operator_role["id"]])
    headers = _login(client, "bounded-account-admin")

    takeover = client.patch(
        f"/api/v1/system/users/{target['id']}",
        json={"password": "attacker-chosen"},
        headers=headers,
    )
    assert takeover.status_code == 403
    assert takeover.json()["detail"] == "不能授予超出自身权限的角色"

    role_change = client.patch(
        f"/api/v1/system/roles/{higher_role['id']}",
        json={"role_name": "越权修改高权限角色"},
        headers=headers,
    )
    assert role_change.status_code == 403
    assert role_change.json()["detail"] == "不能授予超出自身权限的角色"

    role_delete = client.delete(f"/api/v1/system/roles/{higher_role['id']}", headers=headers)
    assert role_delete.status_code == 403
    assert role_delete.json()["detail"] == "不能授予超出自身权限的角色"


def test_role_permission_assignment_cannot_exceed_operator_scope(
    client,
    auth_headers,
    db_session,
):
    """验证角色授权不能超过操作者自身权限范围。"""
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    assign_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:assign")
    ).scalar_one()
    ledger_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "ledger_items")
    ).scalar_one()
    item_add_button = db_session.execute(
        select(Menu).where(Menu.perms == "ledger:item:add")
    ).scalar_one()

    operator_role = _create_role(
        client,
        auth_headers,
        "bounded_role_assigner",
        [role_menu.id, assign_button.id],
    )
    scoped = _assign_permissions(
        client,
        auth_headers,
        operator_role["id"],
        [role_menu.id, assign_button.id],
        data_scope="5",
    )
    assert scoped.status_code == 200, scoped.text
    _create_user(client, auth_headers, "bounded-role-assigner", [operator_role["id"]])
    headers = _login(client, "bounded-role-assigner")
    target = _create_role(client, auth_headers, "target_role")

    denied_permissions = _assign_permissions(
        client,
        headers,
        target["id"],
        [ledger_menu.id, item_add_button.id],
    )
    assert denied_permissions.status_code == 403
    assert denied_permissions.json()["detail"] == "不能授予超出自身权限的角色"

    denied_scope = _assign_permissions(
        client,
        headers,
        target["id"],
        [role_menu.id, assign_button.id],
        data_scope="1",
    )
    assert denied_scope.status_code == 403
    assert denied_scope.json()["detail"] == "不能授予超出自身数据范围的角色"

    unchanged = client.get(f"/api/v1/system/roles/{target['id']}", headers=auth_headers)
    assert unchanged.status_code == 200
    assert unchanged.json()["menu_ids"] == []
    assert unchanged.json()["data_scope"] == "1"

    allowed = _assign_permissions(
        client,
        headers,
        target["id"],
        [role_menu.id, assign_button.id],
        data_scope="5",
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["data_scope"] == "5"


def test_purge_requires_record_write_menu(client, auth_headers, db_session, project):
    """验证彻底清理需要记录写权限菜单。"""
    search_menu = db_session.execute(select(Menu).where(Menu.route_name == "search")).scalar_one()
    role = _create_role(client, auth_headers, "trash_reader", [search_menu.id])
    _create_user(client, auth_headers, "trash-reader", [role["id"]])
    headers = _login(client, "trash-reader")

    item = client.post(
        "/api/v1/ledger/items",
        json={"title": "只读回收站记录", "type": "requirement", "project_id": project.id},
        headers=auth_headers,
    ).json()
    assert client.delete(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).status_code == 204

    assert client.post(
        "/api/v1/ledger/items/purge",
        json={"ids": [item["id"]]},
        headers=headers,
    ).status_code == 403


def test_reminder_menu_matches_item_detail_access(client, auth_headers, db_session, project):
    """验证提醒入口与记录详情访问权限一致。"""
    projects_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "ledger_projects")
    ).scalar_one()
    role = _create_role(client, auth_headers, "project_only_reader", [projects_menu.id])
    _create_user(client, auth_headers, "project-only-reader", [role["id"]])
    headers = _login(client, "project-only-reader")

    assert client.get("/api/v1/ledger/projects", headers=headers).status_code == 200
    assert client.get("/api/v1/ledger/reminders", headers=headers).status_code == 403
    assert client.get("/api/v1/ledger/items", headers=headers).status_code == 403


def test_menu_route_name_is_only_allowed_for_pages(client, auth_headers):
    """验证只有页面菜单可以设置路由名。"""
    for menu_type in ("M", "F"):
        response = client.post(
            "/api/v1/system/menus",
            json={
                "menu_name": f"{menu_type} 菜单",
                "menu_type": menu_type,
                "route_name": "sys_dept",
                "status": "0",
            },
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert response.json()["detail"] == "只有页面菜单可以关联路由名"


def test_any_role_can_be_renamed_disabled_and_deleted(client, auth_headers):
    """验证普通角色可以重命名、停用和删除。"""
    role = _create_role(client, auth_headers, "动态角色")
    user = _create_user(client, auth_headers, "dynamic-role-user", [role["id"]])

    renamed = client.patch(
        f"/api/v1/system/roles/{role['id']}",
        json={"role_name": "动态角色已改名"},
        headers=auth_headers,
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["role_name"] == "动态角色已改名"

    disabled = client.patch(
        f"/api/v1/system/roles/{role['id']}",
        json={"status": "1"},
        headers=auth_headers,
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["status"] == "1"

    deleted = client.delete(f"/api/v1/system/roles/{role['id']}", headers=auth_headers)
    assert deleted.status_code == 204, deleted.text
    assert client.get(f"/api/v1/system/roles/{role['id']}", headers=auth_headers).status_code == 404

    users = client.get("/api/v1/system/users", headers=auth_headers).json()
    assert any(item["id"] == user["id"] and item["roles"] == [] for item in users)


def test_role_menu_assignment_persists_and_updates_permissions(client, auth_headers, db_session):
    """验证角色菜单分配会持久化并刷新权限。"""
    role_page = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    menu_page = db_session.execute(select(Menu).where(Menu.route_name == "sys_menu")).scalar_one()

    role = _create_role(client, auth_headers, "menu_auditor", [role_page.id])
    _create_user(client, auth_headers, "menu-auditor", [role["id"]])
    headers = _login(client, "menu-auditor")

    assert client.get("/api/v1/system/roles", headers=headers).status_code == 200
    assert client.get("/api/v1/system/menus/tree", headers=headers).status_code == 403

    response = _assign_permissions(client, auth_headers, role["id"], [menu_page.id])
    assert response.status_code == 200, response.text
    assert response.json()["menu_ids"] == [menu_page.id]

    detail = client.get(f"/api/v1/system/roles/{role['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["menu_ids"] == [menu_page.id]

    db_session.expire_all()
    assert client.get("/api/v1/system/roles", headers=headers).status_code == 403
    assert client.get("/api/v1/system/menus/tree", headers=headers).status_code == 200


def test_role_users_can_be_assigned_and_unassigned(client, auth_headers):
    """验证角色成员可以分配和移除。"""
    role = _create_role(client, auth_headers, "role_members")
    first = _create_user(client, auth_headers, "role-member-a", [])
    second = _create_user(client, auth_headers, "role-member-b", [])
    endpoint = f"/api/v1/system/roles/{role['id']}/users"

    candidates = client.get(f"/api/v1/system/roles/{role['id']}/user-options", headers=auth_headers)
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
    """验证页面菜单必须使用已注册的静态路由。"""
    response = client.post(
        "/api/v1/system/menus",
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


def test_page_route_fields_come_from_static_route(db_session):
    """验证页面菜单的路由字段来自已注册静态路由。"""
    # 该用例只验证静态路由覆盖；内置管理员账号按规则跳过授权上限校验。
    actor = User(username="admin", display_name="管理员", hashed_password="unused")
    menu = menu_service.create_menu(
        db_session,
        MenuCreate(
            menu_name="部门管理",
            menu_type="C",
            route_name="sys_dept",
            path="/fake/path",
            component="fake/component.vue",
            status="0",
        ),
        actor,
    )

    assert menu.path == "/system/dept"
    assert menu.component == "views/system/dept/index.vue"


def test_menu_editor_cannot_grant_permissions_beyond_self(client, db_session, admin_user):
    """菜单维护者不能写入通配权限，也不能把按钮挂到未授权页面。"""
    from app.core.permissions import collect_permissions
    from app.core.security import create_access_token

    menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_menu")).scalar_one()
    edit = db_session.execute(select(Menu).where(Menu.perms == "system:menu:edit")).scalar_one()
    role = Role(role_name="仅编辑菜单", role_key="menuedit", status="0", data_scope="5", menus=[menu, edit])
    actor = User(
        username="menu-editor",
        display_name="菜单维护员",
        hashed_password="unused",
        dept_id=admin_user.dept_id,
        roles=[role],
    )
    disposable = Menu(menu_name="不应允许删除", menu_type="M", status="0")
    db_session.add_all([actor, disposable])
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}

    assert client.delete(f"/api/v1/system/menus/{disposable.id}", headers=headers).status_code == 403

    wildcard = client.patch(
        f"/api/v1/system/menus/{menu.id}",
        json={"perms": "*"},
        headers=headers,
    )
    assert wildcard.status_code == 403, wildcard.text
    assert "*" not in collect_permissions(db_session, actor)
    assert client.delete(f"/api/v1/system/menus/{disposable.id}", headers=headers).status_code == 403

    foreign_button = client.post(
        "/api/v1/system/menus",
        json={
            "menu_name": "伪造按钮",
            "menu_type": "F",
            "parent_id": menu.id,
            "perms": "system:user:remove",
            "status": "0",
        },
        headers=headers,
    )
    assert foreign_button.status_code == 403, foreign_button.text


@pytest.mark.parametrize("password", ["a" * 73, "密" * 25])
def test_password_longer_than_bcrypt_limit_is_rejected(client, auth_headers, password):
    """按 UTF-8 字节数拒绝 bcrypt 无法处理的密码，而不是返回 500。"""
    response = client.post(
        "/api/v1/system/users",
        json={"username": "long-password", "display_name": "超长密码", "password": password},
        headers=auth_headers,
    )
    assert response.status_code == 422, response.text


def test_menu_page_cannot_bind_a_directory_route(client, auth_headers):
    """验证页面菜单不能绑定目录路由。"""
    response = client.post(
        "/api/v1/system/menus",
        json={
            "menu_name": "目录伪装页面",
            "menu_type": "C",
            "route_name": "ledger",
            "path": "/ledger",
            "status": "0",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "页面菜单必须关联已注册页面"


def test_menu_icon_must_use_iconify_name_format(client, auth_headers):
    """验证菜单图标必须使用 Iconify 名称格式。"""
    invalid = client.post(
        "/api/v1/system/menus",
        json={"menu_name": "图标格式错误", "menu_type": "M", "icon": "mdi menu", "status": "0"},
        headers=auth_headers,
    )
    assert invalid.status_code == 422

    valid = client.post(
        "/api/v1/system/menus",
        json={"menu_name": "离线图标菜单", "menu_type": "M", "icon": "mdi:menu", "status": "0"},
        headers=auth_headers,
    )
    assert valid.status_code == 201, valid.text
    assert valid.json()["icon"] == "mdi:menu"


def test_system_management_routes_use_system_namespace(client, auth_headers):
    """验证系统管理路由使用 sys 命名空间。"""
    response = client.get("/api/v1/system/menus/routes", headers=auth_headers)
    assert response.status_code == 200

    routes = response.json()
    assert routes["sys"]["path"] == "/system"
    assert routes["sys_dept"]["path"] == "/system/dept"
    assert routes["sys_role"]["component"] == "views/system/role/index.vue"
    assert not any(route_name.startswith("settings") for route_name in routes)
    assert not any(route_name.startswith("system") for route_name in routes)


def test_button_menu_cannot_be_parent(client, auth_headers):
    """验证按钮菜单不能作为父节点。"""
    button = client.post(
        "/api/v1/system/menus",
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
        "/api/v1/system/menus",
        json={"menu_name": "子菜单", "menu_type": "M", "parent_id": button.json()["id"], "status": "0"},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "按钮菜单不能作为上级菜单"


def test_menu_with_children_cannot_become_button(client, auth_headers):
    """验证有子节点的菜单不能改成按钮。"""
    parent = client.post(
        "/api/v1/system/menus",
        json={"menu_name": "临时目录", "menu_type": "M", "path": "/temporary", "status": "0"},
        headers=auth_headers,
    )
    assert parent.status_code == 201, parent.text

    child = client.post(
        "/api/v1/system/menus",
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

    response = client.patch(
        f"/api/v1/system/menus/{parent.json()['id']}",
        json={"menu_type": "F"},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "存在子菜单时不能改为按钮菜单"


def test_cascade_delete_removes_selected_menu_subtree(client, auth_headers):
    """验证级联删除会移除选中的菜单子树。"""
    parent = client.post(
        "/api/v1/system/menus",
        json={"menu_name": "临时目录", "menu_type": "M", "path": "/temporary", "status": "0"},
        headers=auth_headers,
    )
    assert parent.status_code == 201, parent.text

    child = client.post(
        "/api/v1/system/menus",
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
        "/api/v1/system/menus/cascade-delete",
        json={"menu_ids": [parent.json()["id"]]},
        headers=auth_headers,
    )
    assert response.status_code == 204, response.text

    tree = client.get("/api/v1/system/menus/tree", headers=auth_headers)
    assert tree.status_code == 200
    assert not any(node["menu_name"] == "临时目录" for node in tree.json())

    role_detail = client.get(f"/api/v1/system/roles/{role['id']}", headers=auth_headers)
    assert role_detail.status_code == 200
    assert role_detail.json()["menu_ids"] == []


def test_removing_assigned_roles_revokes_permissions(client, auth_headers, db_session):
    """验证移除已分配角色会撤销权限。"""
    role_page = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    role = _create_role(client, auth_headers, "temporary_auditor", [role_page.id])
    user = _create_user(client, auth_headers, "former-auditor", [role["id"]])
    headers = _login(client, "former-auditor")
    assert client.get("/api/v1/system/roles", headers=headers).status_code == 200

    response = client.patch(
        f"/api/v1/system/users/{user['id']}",
        json={"role_ids": []},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["roles"] == []
    assert client.get("/api/v1/system/roles", headers=headers).status_code == 403


def test_role_disable_revokes_permissions(
    client,
    auth_headers,
    db_session,
):
    """验证停用角色会撤销权限，重新启用后恢复。"""
    dept_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_dept")).scalar_one()
    role = _create_role(client, auth_headers, "temporary_dept_role", [dept_menu.id])
    _create_user(client, auth_headers, "temporary-dept-user", [role["id"]])
    headers = _login(client, "temporary-dept-user")

    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 200

    disabled = client.patch(
        f"/api/v1/system/roles/{role['id']}",
        json={"status": "1"},
        headers=auth_headers,
    )
    assert disabled.status_code == 200, disabled.text
    me = client.get("/api/v1/system/auth/me", headers=headers).json()
    assert me["role_keys"] == []
    assert me["permissions"] == []
    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 403

    enabled = client.patch(
        f"/api/v1/system/roles/{role['id']}",
        json={"status": "0"},
        headers=auth_headers,
    )
    assert enabled.status_code == 200, enabled.text
    assert client.get("/api/v1/system/depts/tree", headers=headers).status_code == 200


def test_deleting_user_keeps_last_admin(client, db_session, auth_headers, admin_user):
    """验证删除用户时会保留最后一个管理员。"""
    response = client.delete(f"/api/v1/system/users/{admin_user.id}", headers=auth_headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "不能删除当前登录的账号"

    assert db_session.get(type(admin_user), admin_user.id) is not None


def test_custom_role_can_receive_all_system_permissions(client, auth_headers, db_session):
    """验证自定义角色可以获得全部系统权限。"""
    menus = list(db_session.execute(select(Menu).where(Menu.status == "0")).scalars())
    system_menu_ids = [
        menu.id
        for menu in menus
        if menu.route_name in {"sys_dept", "sys_user", "sys_role", "sys_menu"}
        or (menu.perms or "").startswith(("system:dept:", "system:user:", "system:role:", "system:menu:"))
    ]
    role = _create_role(client, auth_headers, "system_operator", system_menu_ids)
    assert role["role_key"] != "admin"
    _create_user(client, auth_headers, "system-operator", [role["id"]])
    headers = _login(client, "system-operator")

    created = client.post(
        "/api/v1/system/depts",
        json={"dept_name": "动态权限部门", "order_num": 0, "status": "0"},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    assert client.get("/api/v1/system/menus/tree", headers=headers).status_code == 200
    assert client.get("/api/v1/system/users", headers=headers).status_code == 200


def test_admin_role_can_be_assigned_to_any_user(client, auth_headers, admin_user):
    """验证管理员角色可以分配给任意用户。"""
    user = _create_user(client, auth_headers, "new-admin", [])
    admin_role = admin_user.roles[0]

    response = client.put(
        f"/api/v1/system/roles/{admin_role.id}/users",
        json={"user_ids": [admin_user.id, user["id"]]},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert {item["username"] for item in response.json()} == {"admin", "new-admin"}

    headers = _login(client, "new-admin")
    me = client.get("/api/v1/system/auth/me", headers=headers)
    assert me.status_code == 200
    assert "admin" in me.json()["role_keys"]
    assert "system:role:assign" in me.json()["permissions"]


def test_protected_admin_role_and_admin_user_cannot_be_removed(
    client,
    auth_headers,
    db_session,
    admin_user,
):
    """验证受保护的管理员角色和账号不能删除。"""
    admin_role = admin_user.roles[0]

    deleted = client.delete(f"/api/v1/system/roles/{admin_role.id}", headers=auth_headers)
    assert deleted.status_code == 400
    assert deleted.json()["detail"] == "系统管理员角色不能删除"
    assert db_session.get(Role, admin_role.id) is not None

    disabled_role = client.patch(
        f"/api/v1/system/roles/{admin_role.id}",
        json={"status": "1"},
        headers=auth_headers,
    )
    assert disabled_role.status_code == 400
    assert disabled_role.json()["detail"] == "系统管理员角色不能停用"

    second_admin = _create_user(client, auth_headers, "second-admin", [admin_role.id])

    removed_member = client.put(
        f"/api/v1/system/roles/{admin_role.id}/users",
        json={"user_ids": []},
        headers=auth_headers,
    )
    assert removed_member.status_code == 400
    assert removed_member.json()["detail"] == "系统管理员账号不能移除系统管理员角色"

    removed_other_member = client.put(
        f"/api/v1/system/roles/{admin_role.id}/users",
        json={"user_ids": [admin_user.id]},
        headers=auth_headers,
    )
    assert removed_other_member.status_code == 200, removed_other_member.text
    assert {item["username"] for item in removed_other_member.json()} == {"admin"}

    removed_role = client.patch(
        f"/api/v1/system/users/{admin_user.id}",
        json={"role_ids": []},
        headers=auth_headers,
    )
    assert removed_role.status_code == 400
    assert removed_role.json()["detail"] == "不能修改自己的角色"

    second_admin_roles = client.patch(
        f"/api/v1/system/users/{second_admin['id']}",
        json={"role_ids": []},
        headers=auth_headers,
    )
    assert second_admin_roles.status_code == 200, second_admin_roles.text
    assert second_admin_roles.json()["roles"] == []

    reassigned = client.put(
        f"/api/v1/system/roles/{admin_role.id}/users",
        json={"user_ids": [admin_user.id, second_admin["id"]]},
        headers=auth_headers,
    )
    assert reassigned.status_code == 200, reassigned.text

    disabled = client.patch(
        f"/api/v1/system/users/{second_admin['id']}",
        json={"is_active": False},
        headers=auth_headers,
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["is_active"] is False

    deleted_user = client.delete(
        f"/api/v1/system/users/{second_admin['id']}",
        headers=auth_headers,
    )
    assert deleted_user.status_code == 204, deleted_user.text


def test_role_assign_permission_is_independent_from_role_edit(client, auth_headers, db_session):
    """验证角色分配权限独立于角色编辑权限。"""
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    assign_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:assign")
    ).scalar_one()
    assigner_role = _create_role(
        client,
        auth_headers,
        "permission_assigner",
        [role_menu.id, assign_button.id],
    )
    target_role = _create_role(client, auth_headers, "permission_target")
    _create_user(client, auth_headers, "permission-assigner", [assigner_role["id"]])
    headers = _login(client, "permission-assigner")

    options = client.get("/api/v1/system/roles/menu-options", headers=headers)
    assert options.status_code == 200, options.text
    assert any(node["route_name"] == "sys_role" for node in options.json())
    assert client.get(f"/api/v1/system/roles/{target_role['id']}/users", headers=headers).status_code == 403

    assigned = _assign_permissions(client, headers, target_role["id"], [role_menu.id])
    assert assigned.status_code == 200, assigned.text

    edited = client.patch(
        f"/api/v1/system/roles/{target_role['id']}",
        json={"role_name": "should-not-change"},
        headers=headers,
    )
    assert edited.status_code == 403


def test_role_menu_options_are_filtered_by_operator_grant_scope(
    client,
    auth_headers,
    db_session,
):
    """验证角色菜单选项会按操作者授权范围过滤。"""
    system_directory = db_session.execute(
        select(Menu).where(Menu.path == "/system", Menu.menu_type == "M")
    ).scalar_one()
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    user_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_user")).scalar_one()
    assign_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:assign")
    ).scalar_one()
    role_menu.parent_id = system_directory.id
    user_menu.parent_id = system_directory.id
    assign_button.parent_id = role_menu.id
    db_session.commit()

    operator_role = _create_role(
        client,
        auth_headers,
        "limited_menu_options",
        [role_menu.id, assign_button.id],
    )
    _create_user(client, auth_headers, "limited-menu-options", [operator_role["id"]])
    headers = _login(client, "limited-menu-options")

    response = client.get("/api/v1/system/roles/menu-options", headers=headers)
    assert response.status_code == 200, response.text
    assert _menu_option_ids(response.json()) == {
        system_directory.id,
        role_menu.id,
        assign_button.id,
    }


def test_admin_role_menu_options_include_full_tree(client, auth_headers, db_session):
    """验证管理员配置角色时能看到完整菜单树。"""
    expected_ids = set(db_session.execute(select(Menu.id)).scalars())

    response = client.get("/api/v1/system/roles/menu-options", headers=auth_headers)
    assert response.status_code == 200, response.text
    assert _menu_option_ids(response.json()) == expected_ids


def test_limited_assigner_cannot_edit_higher_role(
    client,
    auth_headers,
    db_session,
):
    """验证受限分配者不能编辑更高角色的菜单权限。"""
    role_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_role")).scalar_one()
    assign_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:assign")
    ).scalar_one()
    ledger_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "ledger_items")
    ).scalar_one()
    item_add_button = db_session.execute(
        select(Menu).where(Menu.perms == "ledger:item:add")
    ).scalar_one()

    operator_role = _create_role(
        client,
        auth_headers,
        "limited_menu_editor",
        [role_menu.id, assign_button.id],
    )
    _create_user(client, auth_headers, "limited-menu-editor", [operator_role["id"]])
    headers = _login(client, "limited-menu-editor")

    higher_page_role = _create_role(client, auth_headers, "higher_page_role", [ledger_menu.id])
    denied_page = _assign_permissions(
        client,
        headers,
        higher_page_role["id"],
        [role_menu.id],
    )
    assert denied_page.status_code == 403
    assert denied_page.json()["detail"] == "不能授予超出自身页面权限的角色"

    higher_button_role = _create_role(
        client,
        auth_headers,
        "higher_button_role",
        [ledger_menu.id, item_add_button.id],
    )
    denied_button = _assign_permissions(
        client,
        headers,
        higher_button_role["id"],
        [role_menu.id],
    )
    assert denied_button.status_code == 403
    assert denied_button.json()["detail"] == "不能授予超出自身权限的角色"

    unchanged = client.get(
        f"/api/v1/system/roles/{higher_button_role['id']}",
        headers=auth_headers,
    )
    assert unchanged.status_code == 200
    assert item_add_button.id in unchanged.json()["menu_ids"]


def test_user_editor_cannot_assign_roles(
    client,
    auth_headers,
    db_session,
    admin_user,
):
    """验证用户编辑者没有成员权限时不能分配角色。"""
    user_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_user")).scalar_one()
    add_button = db_session.execute(select(Menu).where(Menu.perms == "system:user:add")).scalar_one()
    role = _create_role(client, auth_headers, "user_editor", [user_menu.id, add_button.id])
    _create_user(client, auth_headers, "user-editor", [role["id"]])
    headers = _login(client, "user-editor")

    created = client.post(
        "/api/v1/system/users",
        json={
            "username": "no-role-user",
            "display_name": "无角色用户",
            "password": "pass1234",
            "role_ids": [],
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text

    with_role = client.post(
        "/api/v1/system/users",
        json={
            "username": "escalated-user",
            "display_name": "越权用户",
            "password": "pass1234",
            "role_ids": [admin_user.roles[0].id],
        },
        headers=headers,
    )
    assert with_role.status_code == 403
    assert with_role.json()["detail"] == "没有分配角色的权限"

    updated = client.patch(
        f"/api/v1/system/users/{created.json()['id']}",
        json={"role_ids": [admin_user.roles[0].id]},
        headers=headers,
    )
    assert updated.status_code == 403

    assigned = client.patch(
        f"/api/v1/system/users/{created.json()['id']}",
        json={"role_ids": [admin_user.roles[0].id]},
        headers=auth_headers,
    )
    assert assigned.status_code == 200, assigned.text

    cleared = client.patch(
        f"/api/v1/system/users/{created.json()['id']}",
        json={"role_ids": []},
        headers=headers,
    )
    assert cleared.status_code == 403
    assert cleared.json()["detail"] == "没有分配角色的权限"


def test_role_member_can_assign_roles(
    client,
    auth_headers,
    db_session,
):
    """验证角色成员权限可以在没有用户编辑权限时分配角色。"""
    user_menu = db_session.execute(select(Menu).where(Menu.route_name == "sys_user")).scalar_one()
    member_button = db_session.execute(
        select(Menu).where(Menu.perms == "system:role:member")
    ).scalar_one()
    assigner_role = _create_role(
        client,
        auth_headers,
        "role_member_only",
        [user_menu.id, member_button.id],
    )
    target_role = _create_role(client, auth_headers, "role_member_target")
    target = _create_user(client, auth_headers, "member-target", [])
    _create_user(client, auth_headers, "role-member-only", [assigner_role["id"]])
    headers = _login(client, "role-member-only")

    assigned = client.patch(
        f"/api/v1/system/users/{target['id']}",
        json={"role_ids": [target_role["id"]]},
        headers=headers,
    )
    assert assigned.status_code == 200, assigned.text
    assert [role["role_key"] for role in assigned.json()["roles"]] == [target_role["role_key"]]

    edited = client.patch(
        f"/api/v1/system/users/{target['id']}",
        json={"display_name": "should-not-change"},
        headers=headers,
    )
    assert edited.status_code == 403
    assert edited.json()["detail"] == "没有修改用户资料的权限"
