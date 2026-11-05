"""角色数据范围在记录、工时、统计和提醒接口中的行为。"""

from sqlalchemy import select

from app.models import Menu


def _create_dept(client, headers, name: str, parent_id: int | None = None) -> dict:
    response = client.post(
        "/api/v1/depts",
        json={"dept_name": name, "parent_id": parent_id, "order_num": 0, "status": "0"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_role(
    client,
    headers,
    name: str,
    menu_ids: list[int],
    data_scope: str,
    *,
    dept_ids: list[int] | None = None,
    dept_check_strictly: bool = True,
) -> dict:
    response = client.post(
        "/api/v1/roles",
        json={
            "role_name": name,
            "role_sort": 10,
            "status": "0",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    role = response.json()
    assigned = client.put(
        f"/api/v1/roles/{role['id']}/permissions",
        json={
            "data_scope": data_scope,
            "menu_check_strictly": True,
            "dept_check_strictly": dept_check_strictly,
            "menu_ids": menu_ids,
            "dept_ids": dept_ids or [],
        },
        headers=headers,
    )
    assert assigned.status_code == 200, assigned.text
    return assigned.json()


def _create_user(
    client,
    headers,
    username: str,
    role_ids: list[int],
    dept_id: int | None = None,
) -> dict:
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


def _create_item(
    client,
    headers,
    title: str,
    reporter_id: int,
    assignee_id: int | None = None,
    due_date: str = "2026-10-30",
    dept_id: int | None = None,
    project_id: int | None = None,
) -> dict:
    payload = {
        "title": title,
        "type": "requirement",
        "reporter_id": reporter_id,
        "assignee_id": assignee_id,
        "due_date": due_date,
        "dept_id": dept_id,
        "project_id": project_id,
    }
    response = client.post(
        "/api/v1/items",
        json=payload,
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_worklog(
    client,
    headers,
    user_id: int,
    item_id: int,
    days: float,
    dept_id: int | None = None,
) -> dict:
    response = client.post(
        "/api/v1/worklogs",
        json={
            "user_id": user_id,
            "item_id": item_id,
            "work_date": "2026-10-22",
            "days": days,
            "dept_id": dept_id,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_project(
    client,
    headers,
    name: str,
    dept_id: int,
    owner_id: int,
) -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "dept_id": dept_id, "owner_id": owner_id},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _ledger_menu_id(db_session) -> int:
    return db_session.execute(select(Menu.id).where(Menu.route_name == "records_ledger")).scalar_one()


def _route_menu_id(db_session, route_name: str) -> int:
    return db_session.execute(select(Menu.id).where(Menu.route_name == route_name)).scalar_one()


def _button_menu_ids(db_session, *permissions: str) -> list[int]:
    return list(db_session.execute(select(Menu.id).where(Menu.perms.in_(permissions))).scalars())


def test_self_data_scope_filters_records_worklogs_stats_and_reminders(
    client,
    auth_headers,
    db_session,
):
    dept = _create_dept(client, auth_headers, "数据范围测试部")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(
        client,
        auth_headers,
        "仅本人",
        [ledger_menu, *_button_menu_ids(db_session, "ledger:worklog:edit")],
        "5",
    )
    alice = _create_user(client, auth_headers, "scope-alice", [role["id"]], dept["id"])
    bob = _create_user(client, auth_headers, "scope-bob", [role["id"]], dept["id"])

    alice_item = _create_item(client, auth_headers, "Alice 的记录", alice["id"])
    bob_item = _create_item(client, auth_headers, "Bob 的记录", bob["id"])
    alice_log = _create_worklog(client, auth_headers, alice["id"], alice_item["id"], 1)
    bob_log = _create_worklog(client, auth_headers, bob["id"], bob_item["id"], 2)
    headers = _login(client, "scope-alice")

    listed = client.get("/api/v1/items", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert [item["title"] for item in listed.json()["items"]] == ["Alice 的记录"]
    assert client.get(f"/api/v1/items/{bob_item['id']}", headers=headers).status_code == 404

    worklogs = client.get("/api/v1/worklogs", headers=headers)
    assert worklogs.status_code == 200
    assert worklogs.json()["total"] == 1
    assert worklogs.json()["items"][0]["id"] == alice_log["id"]
    assert client.patch(
        f"/api/v1/worklogs/{bob_log['id']}",
        json={"days": 3},
        headers=headers,
    ).status_code == 404

    overview = client.get("/api/v1/stats/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["total"] == 1

    reminders = client.get(
        "/api/v1/reminders",
        params={"scope": "all", "horizon_days": 30},
        headers=headers,
    )
    assert reminders.status_code == 200
    assert [item["item"]["title"] for item in reminders.json()["items"]] == ["Alice 的记录"]


def test_department_data_scope_can_include_children(client, auth_headers, db_session):
    parent = _create_dept(client, auth_headers, "范围父部门")
    child = _create_dept(client, auth_headers, "范围子部门", parent["id"])
    outsider = _create_dept(client, auth_headers, "范围外部部门")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(client, auth_headers, "本部门", [ledger_menu], "3")
    operator = _create_user(client, auth_headers, "scope-dept", [role["id"]], parent["id"])
    child_user = _create_user(client, auth_headers, "scope-child", [role["id"]], child["id"])
    outside_user = _create_user(client, auth_headers, "scope-outside", [role["id"]], outsider["id"])

    _create_item(client, auth_headers, "父部门记录", operator["id"])
    _create_item(client, auth_headers, "子部门记录", child_user["id"])
    _create_item(client, auth_headers, "外部部门记录", outside_user["id"])
    headers = _login(client, "scope-dept")

    own_department = client.get("/api/v1/items", headers=headers)
    assert own_department.status_code == 200
    assert [item["title"] for item in own_department.json()["items"]] == ["父部门记录"]

    updated = client.put(
        f"/api/v1/roles/{role['id']}/permissions",
        json={
            "data_scope": "4",
            "menu_check_strictly": True,
            "dept_check_strictly": True,
            "menu_ids": [ledger_menu],
            "dept_ids": [],
        },
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text

    with_children = client.get("/api/v1/items", headers=headers)
    assert with_children.status_code == 200
    assert {item["title"] for item in with_children.json()["items"]} == {"父部门记录", "子部门记录"}


def test_empty_custom_scope_cannot_create_business_data(client, auth_headers, db_session):
    dept = _create_dept(client, auth_headers, "空范围部门")
    menu_ids = [
        _route_menu_id(db_session, "records_ledger"),
        _route_menu_id(db_session, "records_projects"),
        _route_menu_id(db_session, "records_library"),
        *_button_menu_ids(
            db_session,
            "ledger:item:add",
            "ledger:project:add",
            "ledger:worklog:add",
            "library:document:upload",
        ),
    ]
    role = _create_role(
        client,
        auth_headers,
        "空自定义范围",
        menu_ids,
        "2",
        dept_ids=[],
    )
    user = _create_user(client, auth_headers, "scope-empty", [role["id"]], dept["id"])
    headers = _login(client, "scope-empty")

    item = client.post(
        "/api/v1/items",
        json={"title": "不应创建", "type": "requirement", "due_date": "2026-10-30"},
        headers=headers,
    )
    assert item.status_code == 403, item.text
    assert item.json()["detail"] == "没有可用的数据归属部门"

    project = client.post(
        "/api/v1/projects",
        json={"name": "不应创建的项目"},
        headers=headers,
    )
    assert project.status_code == 403, project.text
    assert "没有" in project.json()["detail"]

    worklog = client.post(
        "/api/v1/worklogs",
        json={
            "user_id": user["id"],
            "title": "不应创建",
            "content": "不应创建",
            "work_date": "2026-10-22",
            "days": 1,
        },
        headers=headers,
    )
    assert worklog.status_code == 403, worklog.text

    upload = client.post(
        "/api/v1/library/uploads",
        files={"file": ("note.txt", b"empty scope", "text/plain")},
        data={"category": "other"},
        headers=headers,
    )
    assert upload.status_code == 403, upload.text
    assert upload.json()["detail"] == "没有可用的资料归属部门"


def test_user_and_role_member_management_respect_data_scope(client, auth_headers, db_session):
    own_dept = _create_dept(client, auth_headers, "成员范围本部门")
    other_dept = _create_dept(client, auth_headers, "成员范围其他部门")
    manager_role = _create_role(
        client,
        auth_headers,
        "成员范围管理员",
        [
            _route_menu_id(db_session, "sys_user"),
            _route_menu_id(db_session, "sys_role"),
            *_button_menu_ids(
                db_session,
                "system:user:add",
                "system:user:edit",
                "system:user:remove",
                "system:role:member",
            ),
        ],
        "3",
    )
    manager = _create_user(
        client,
        auth_headers,
        "scope-user-manager",
        [manager_role["id"]],
        own_dept["id"],
    )
    other_user = _create_user(client, auth_headers, "scope-user-other", [], other_dept["id"])
    target_role = _create_role(
        client,
        auth_headers,
        "成员范围目标角色",
        [],
        "2",
        dept_ids=[own_dept["id"]],
    )
    assigned = client.put(
        f"/api/v1/roles/{target_role['id']}/users",
        json={"user_ids": [other_user["id"]]},
        headers=auth_headers,
    )
    assert assigned.status_code == 200, assigned.text

    headers = _login(client, "scope-user-manager")

    users = client.get("/api/v1/users", headers=headers)
    assert users.status_code == 200, users.text
    assert {entry["id"] for entry in users.json()} == {manager["id"]}

    options = client.get(f"/api/v1/roles/{target_role['id']}/user-options", headers=headers)
    assert options.status_code == 200, options.text
    assert {entry["id"] for entry in options.json()} == {manager["id"]}

    forbidden_patch = client.patch(
        f"/api/v1/users/{other_user['id']}",
        json={"display_name": "越权修改"},
        headers=headers,
    )
    assert forbidden_patch.status_code == 403

    forbidden_create = client.post(
        "/api/v1/users",
        json={
            "username": "scope-user-outside",
            "display_name": "越权新建",
            "password": "pass1234",
            "dept_id": other_dept["id"],
            "role_ids": [],
        },
        headers=headers,
    )
    assert forbidden_create.status_code == 403

    forbidden_assign = client.put(
        f"/api/v1/roles/{target_role['id']}/users",
        json={"user_ids": [other_user["id"]]},
        headers=headers,
    )
    assert forbidden_assign.status_code == 403

    # 整体覆盖时不能把关在数据范围外的既有成员顺手删掉。
    preserved = client.put(
        f"/api/v1/roles/{target_role['id']}/users",
        json={"user_ids": []},
        headers=headers,
    )
    assert preserved.status_code == 200, preserved.text
    assert other_user["id"] not in {entry["id"] for entry in preserved.json()}
    admin_users = client.get(
        f"/api/v1/roles/{target_role['id']}/users",
        headers=auth_headers,
    )
    assert admin_users.status_code == 200
    assert other_user["id"] in {entry["id"] for entry in admin_users.json()}


def test_purge_all_respects_self_data_scope(client, auth_headers, db_session):
    dept = _create_dept(client, auth_headers, "彻底删除范围测试部")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(
        client,
        auth_headers,
        "彻底删除仅本人",
        [ledger_menu, *_button_menu_ids(db_session, "ledger:item:remove")],
        "5",
    )
    alice = _create_user(client, auth_headers, "purge-scope-alice", [role["id"]], dept["id"])
    bob = _create_user(client, auth_headers, "purge-scope-bob", [role["id"]], dept["id"])

    alice_item = _create_item(client, auth_headers, "Alice 的回收站记录", alice["id"])
    bob_item = _create_item(client, auth_headers, "Bob 的回收站记录", bob["id"])
    for item_id in (alice_item["id"], bob_item["id"]):
        assert client.delete(f"/api/v1/items/{item_id}", headers=auth_headers).status_code == 204

    headers = _login(client, "purge-scope-alice")
    response = client.post(
        "/api/v1/items/purge",
        json={"ids": [], "purge_all": True},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"purged": 1, "missing": []}
    assert client.get("/api/v1/items?deleted=true", headers=headers).json()["total"] == 0

    admin_trash = client.get("/api/v1/items?deleted=true", headers=auth_headers).json()
    assert [item["id"] for item in admin_trash["items"]] == [bob_item["id"]]


def test_custom_department_and_multiple_roles_are_unioned(client, auth_headers, db_session):
    first = _create_dept(client, auth_headers, "联合范围 A")
    second = _create_dept(client, auth_headers, "联合范围 B")
    ledger_menu = _ledger_menu_id(db_session)
    first_role = _create_role(client, auth_headers, "自定义 A", [ledger_menu], "2", dept_ids=[first["id"]])
    second_role = _create_role(client, auth_headers, "自定义 B", [ledger_menu], "2", dept_ids=[second["id"]])
    _create_user(client, auth_headers, "scope-union", [first_role["id"], second_role["id"]], first["id"])
    first_user = _create_user(client, auth_headers, "scope-a", [first_role["id"]], first["id"])
    second_user = _create_user(client, auth_headers, "scope-b", [second_role["id"]], second["id"])
    outside_user = _create_user(client, auth_headers, "scope-c", [second_role["id"]], None)

    _create_item(client, auth_headers, "范围 A 记录", first_user["id"])
    _create_item(client, auth_headers, "范围 B 记录", second_user["id"])
    _create_item(client, auth_headers, "范围外记录", outside_user["id"])
    headers = _login(client, "scope-union")

    response = client.get("/api/v1/items", headers=headers)
    assert response.status_code == 200
    assert {item["title"] for item in response.json()["items"]} == {"范围 A 记录", "范围 B 记录"}

    summaries = client.get("/api/v1/projects/summary", headers=headers)
    assert summaries.status_code == 200


def test_custom_department_scope_does_not_implicitly_include_self(
    client,
    auth_headers,
    db_session,
):
    own_dept = _create_dept(client, auth_headers, "自定义范围本人部门")
    selected_dept = _create_dept(client, auth_headers, "自定义范围目标部门")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(
        client,
        auth_headers,
        "自定义部门不含本人",
        [ledger_menu],
        "2",
        dept_ids=[selected_dept["id"]],
    )
    operator = _create_user(client, auth_headers, "scope-custom-operator", [role["id"]], own_dept["id"])
    selected_user = _create_user(
        client,
        auth_headers,
        "scope-custom-selected",
        [role["id"]],
        selected_dept["id"],
    )

    _create_item(client, auth_headers, "本人部门记录", operator["id"])
    _create_item(client, auth_headers, "所选部门记录", selected_user["id"])
    headers = _login(client, "scope-custom-operator")

    response = client.get("/api/v1/items", headers=headers)
    assert response.status_code == 200
    assert [item["title"] for item in response.json()["items"]] == ["所选部门记录"]


def test_ai_draft_similar_records_respect_data_scope(client, auth_headers, db_session):
    dept = _create_dept(client, auth_headers, "AI 查重范围测试部")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(client, auth_headers, "AI 查重仅本人", [ledger_menu], "5")
    alice = _create_user(client, auth_headers, "scope-ai-alice", [role["id"]], dept["id"])
    bob = _create_user(client, auth_headers, "scope-ai-bob", [role["id"]], dept["id"])

    own_item = _create_item(client, auth_headers, "同名重复记录", alice["id"])
    other_item = _create_item(client, auth_headers, "同名重复记录", bob["id"])
    headers = _login(client, "scope-ai-alice")

    response = client.post(
        "/api/v1/ai/parse",
        json={"text": "同名重复记录", "use_llm": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    similar_ids = {hit["item"]["id"] for hit in response.json()["similar"]}
    assert own_item["id"] in similar_ids
    assert other_item["id"] not in similar_ids


def test_department_scope_uses_business_ownership_after_user_moves(
    client,
    auth_headers,
    db_session,
):
    old_dept = _create_dept(client, auth_headers, "调岗前部门")
    new_dept = _create_dept(client, auth_headers, "调岗后部门")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(client, auth_headers, "本部门历史归属", [ledger_menu], "3")
    operator = _create_user(client, auth_headers, "scope-moved", [role["id"]], old_dept["id"])

    old_item = _create_item(client, auth_headers, "调岗前记录", operator["id"], dept_id=old_dept["id"])
    new_item = _create_item(client, auth_headers, "调岗后记录", operator["id"], dept_id=new_dept["id"])

    moved = client.patch(
        f"/api/v1/users/{operator['id']}",
        json={"dept_id": new_dept["id"]},
        headers=auth_headers,
    )
    assert moved.status_code == 200, moved.text

    headers = _login(client, "scope-moved")
    listed = client.get("/api/v1/items", headers=headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [new_item["id"]]
    assert old_item["id"] not in {item["id"] for item in listed.json()["items"]}


def test_self_scope_keeps_historical_records_after_user_moves(
    client,
    auth_headers,
    db_session,
):
    old_dept = _create_dept(client, auth_headers, "本人历史旧部门")
    new_dept = _create_dept(client, auth_headers, "本人历史新部门")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(client, auth_headers, "仅本人历史归属", [ledger_menu], "5")
    operator = _create_user(client, auth_headers, "scope-self-moved", [role["id"]], old_dept["id"])
    item = _create_item(client, auth_headers, "本人历史记录", operator["id"], dept_id=old_dept["id"])

    moved = client.patch(
        f"/api/v1/users/{operator['id']}",
        json={"dept_id": new_dept["id"]},
        headers=auth_headers,
    )
    assert moved.status_code == 200, moved.text

    headers = _login(client, "scope-self-moved")
    listed = client.get("/api/v1/items", headers=headers)
    assert listed.status_code == 200
    assert [entry["id"] for entry in listed.json()["items"]] == [item["id"]]


def test_explicit_department_outside_scope_is_rejected(client, auth_headers, db_session):
    own_dept = _create_dept(client, auth_headers, "显式归属本人部门")
    other_dept = _create_dept(client, auth_headers, "显式归属其他部门")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(client, auth_headers, "显式归属校验", [ledger_menu], "3")
    operator = _create_user(client, auth_headers, "scope-explicit", [role["id"]], own_dept["id"])
    item = _create_item(client, auth_headers, "显式归属校验记录", operator["id"], dept_id=own_dept["id"])
    headers = _login(client, "scope-explicit")

    denied_item = client.post(
        "/api/v1/items",
        json={"title": "越权部门记录", "dept_id": other_dept["id"]},
        headers=headers,
    )
    assert denied_item.status_code == 403

    denied_worklog = client.post(
        "/api/v1/worklogs",
        json={
            "item_id": item["id"],
            "work_date": "2026-10-22",
            "days": 1,
            "dept_id": other_dept["id"],
        },
        headers=headers,
    )
    assert denied_worklog.status_code == 403


def test_project_list_summary_and_user_options_respect_department_scope(
    client,
    auth_headers,
    db_session,
):
    own_dept = _create_dept(client, auth_headers, "项目范围本人部门")
    other_dept = _create_dept(client, auth_headers, "项目范围其他部门")
    ledger_menu = _ledger_menu_id(db_session)
    role = _create_role(client, auth_headers, "项目范围本部门", [ledger_menu], "3")
    operator = _create_user(client, auth_headers, "scope-project", [role["id"]], own_dept["id"])
    other_user = _create_user(client, auth_headers, "scope-project-other", [], other_dept["id"])
    own_project = _create_project(client, auth_headers, "本部门项目", own_dept["id"], operator["id"])
    other_project = _create_project(client, auth_headers, "其他部门项目", other_dept["id"], other_user["id"])
    _create_item(
        client,
        auth_headers,
        "本部门项目记录",
        operator["id"],
        dept_id=own_dept["id"],
        project_id=own_project["id"],
    )
    _create_item(
        client,
        auth_headers,
        "其他部门项目记录",
        other_user["id"],
        dept_id=other_dept["id"],
        project_id=other_project["id"],
    )
    headers = _login(client, "scope-project")

    projects = client.get("/api/v1/projects", headers=headers)
    assert projects.status_code == 200
    assert [project["id"] for project in projects.json()] == [own_project["id"]]

    summaries = client.get("/api/v1/projects/summary", headers=headers)
    assert summaries.status_code == 200
    assert [row["project_id"] for row in summaries.json()] == [own_project["id"]]

    options = client.get("/api/v1/users/options", headers=headers)
    assert options.status_code == 200
    assert {entry["id"] for entry in options.json()} == {operator["id"]}

    dept_options = client.get("/api/v1/depts/business-options", headers=headers)
    assert dept_options.status_code == 200
    assert {entry["id"] for entry in dept_options.json()} == {own_dept["id"]}


def test_qa_does_not_resolve_names_outside_data_scope(client, auth_headers, db_session):
    """问答按库里的真实项目 / 成员名匹配，但只能匹配当前用户可见范围内的名字。"""
    search_menu = db_session.execute(
        select(Menu.id).where(Menu.route_name == "search")
    ).scalar_one()
    inside_dept = _create_dept(client, auth_headers, "问答可见部")
    outside_dept = _create_dept(client, auth_headers, "问答不可见部")
    role = _create_role(client, auth_headers, "本部门问答", [search_menu], "3")
    insider = _create_user(client, auth_headers, "scope-qa-insider", [role["id"]], inside_dept["id"])
    outsider = _create_user(client, auth_headers, "scope-qa-outsider", [role["id"]], outside_dept["id"])

    inside_project = _create_project(client, auth_headers, "可见项目甲", inside_dept["id"], insider["id"])
    outside_project = _create_project(client, auth_headers, "隐藏项目乙", outside_dept["id"], outsider["id"])
    headers = _login(client, "scope-qa-insider")

    inside = client.post(
        "/api/v1/ai/ask",
        json={"question": "可见项目甲有哪些未处理记录", "use_llm": False},
        headers=headers,
    )
    assert inside.status_code == 200, inside.text
    assert inside.json()["query"].get("project_id") == inside_project["id"]

    outside = client.post(
        "/api/v1/ai/ask",
        json={"question": "隐藏项目乙有哪些未处理记录", "use_llm": False},
        headers=headers,
    )
    assert outside.status_code == 200, outside.text
    assert "project_id" not in outside.json()["query"]
    assert outside_project["id"] not in outside.json()["query"].values()

    member_inside = client.post(
        "/api/v1/ai/ask",
        json={"question": "scope-qa-insider 的未处理记录", "use_llm": False},
        headers=headers,
    )
    assert member_inside.json()["query"].get("assignee_id") == insider["id"]

    member_outside = client.post(
        "/api/v1/ai/ask",
        json={"question": "scope-qa-outsider 的未处理记录", "use_llm": False},
        headers=headers,
    )
    assert "assignee_id" not in member_outside.json()["query"]
