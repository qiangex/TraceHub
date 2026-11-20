"""工时（人天）报工：明细、汇总、上报清单与导出。"""

from io import BytesIO

from openpyxl import load_workbook

from app.core.security import create_access_token, hash_password
from app.models import Role, User

API = "/api/v1/ledger/worklogs"


def test_item_detail_worklog_totals_follow_scope(
    client,
    auth_headers,
    admin_user,
    db_session,
):
    """记录详情和修改响应中的工时小结只统计可见工时。"""
    role = Role(role_name="本人", role_key="self", data_scope="5", status="0", menus=list(admin_user.roles[0].menus))
    actor = User(
        username="self-worker", display_name="本人", hashed_password="unused", dept_id=admin_user.dept_id, roles=[role]
    )
    db_session.add(actor)
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}
    item = _create_item(client, headers)
    _add_worklog(client, auth_headers, item["id"], 7.5, "2026-11-19")
    _add_worklog(client, headers, item["id"], 0.5, "2026-11-19")
    path = f"/api/v1/ledger/items/{item['id']}"
    for response in (
        client.get(path, headers=headers),
        client.patch(path, json={"description": "修改后"}, headers=headers),
        client.post(f"{path}/status", json={"to": "in_progress"}, headers=headers),
    ):
        assert response.status_code == 200, response.text
        assert response.json()["actual_days"] == 0.5
        assert response.json()["worklog_count"] == 1
    all_rows = client.get(path, headers=auth_headers).json()
    assert all_rows["actual_days"] == 8
    assert all_rows["worklog_count"] == 2
    assert client.get(API, params={"item_id": item["id"]}, headers=headers).json()["total"] == 1


def _create_item(client, headers, **overrides) -> dict:
    """创建报工测试用记录。"""
    payload = {"title": "示例需求", "type": "requirement", **overrides}
    response = client.post("/api/v1/ledger/items", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _add_worklog(client, headers, item_id: int, days: float, work_date: str, **overrides):
    """创建测试报工。"""
    payload = {"item_id": item_id, "work_date": work_date, "days": days, **overrides}
    response = client.post(API, json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_and_list_worklog(client, auth_headers):
    """验证创建报工后可以在列表中查到。"""
    item = _create_item(client, auth_headers, estimated_days=3)
    created = _add_worklog(client, auth_headers, item["id"], 1.5, "2026-04-10", note="联调")

    assert created["days"] == 1.5
    assert created["item_code"] == item["code"]
    assert created["item_title"] == item["title"]
    assert created["title"] == item["title"]
    assert created["content"] == item["title"]
    assert created["kind"] == "actual"
    assert created["user"]["username"] == "admin"

    listed = client.get(API, headers=auth_headers).json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == created["id"]


def test_worklog_filters_by_month_and_item(client, auth_headers):
    """验证报工可以按月份和记录筛选。"""
    item = _create_item(client, auth_headers)
    _add_worklog(client, auth_headers, item["id"], 2, "2026-03-31")
    _add_worklog(client, auth_headers, item["id"], 0.5, "2026-04-01")

    april = client.get(API, params={"month": "2026-04"}, headers=auth_headers).json()
    assert april["total"] == 1
    assert april["items"][0]["work_date"] == "2026-04-01"

    by_item = client.get(API, params={"item_id": item["id"]}, headers=auth_headers).json()
    assert by_item["total"] == 2


def test_worklog_filters_by_item_link_status(client, auth_headers):
    """验证报工可以按是否关联记录筛选。"""
    item = _create_item(client, auth_headers)
    linked = _add_worklog(client, auth_headers, item["id"], 1, "2026-04-01")
    standalone = client.post(
        API,
        json={"title": "培训分享", "work_date": "2026-04-02", "days": 0.5},
        headers=auth_headers,
    )
    assert standalone.status_code == 201, standalone.text

    linked_only = client.get(API, params={"has_item": "true"}, headers=auth_headers).json()
    assert linked_only["total"] == 1
    assert linked_only["items"][0]["id"] == linked["id"]

    unlinked_only = client.get(API, params={"has_item": "false"}, headers=auth_headers).json()
    assert unlinked_only["total"] == 1
    assert unlinked_only["items"][0]["id"] == standalone.json()["id"]


def test_worklog_list_supports_table_sorting(client, auth_headers):
    """验证报工列表支持表格排序。"""
    item = _create_item(client, auth_headers)
    _add_worklog(client, auth_headers, item["id"], 2, "2026-04-01")
    _add_worklog(client, auth_headers, item["id"], 0.5, "2026-04-03")
    _add_worklog(client, auth_headers, item["id"], 1, "2026-04-02")

    by_days = client.get(API, params={"sort": "days"}, headers=auth_headers).json()
    assert [row["days"] for row in by_days["items"]] == [0.5, 1.0, 2.0]

    by_days_desc = client.get(API, params={"sort": "-days"}, headers=auth_headers).json()
    assert [row["days"] for row in by_days_desc["items"]] == [2.0, 1.0, 0.5]

    by_date = client.get(API, params={"sort": "work_date"}, headers=auth_headers).json()
    assert [row["work_date"] for row in by_date["items"]] == ["2026-04-01", "2026-04-02", "2026-04-03"]

    default_sort = client.get(API, headers=auth_headers).json()
    assert [row["work_date"] for row in default_sort["items"]] == ["2026-04-03", "2026-04-02", "2026-04-01"]

    for field in ("title", "kind", "user_name", "project_name", "dept_name"):
        response = client.get(API, params={"sort": field}, headers=auth_headers)
        assert response.status_code == 200, response.text


def test_standalone_worklog_without_item(client, auth_headers, project):
    """验证不关联记录的独立报工可以创建。"""
    response = client.post(
        API,
        json={
            "content": "梳理档案借阅流程",
            "project_id": project.id,
            "work_date": "2026-04-11",
            "days": 1.5,
        },
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["item_id"] is None
    assert created["title"] == "梳理档案借阅流程"
    assert created["content"] == "梳理档案借阅流程"
    assert created["item_code"] == ""
    assert created["project_name"] == project.name

    summary = client.get(f"{API}/summary", params={"month": "2026-04"}, headers=auth_headers).json()
    assert summary["total_days"] == 1.5
    assert summary["item_count"] == 1
    assert summary["by_project"] == [
        {"key": str(project.id), "label": project.name, "days": 1.5, "count": 1, "item_count": 1}
    ]

    export = client.get(f"{API}/export", params={"month": "2026-04"}, headers=auth_headers)
    assert export.status_code == 200
    worksheet = load_workbook(BytesIO(export.content)).active
    rows = list(worksheet.iter_rows(min_row=2, values_only=True))
    assert any(row[4] == "梳理档案借阅流程" and row[5] == "梳理档案借阅流程" for row in rows)


def test_worklog_requires_content_or_item(client, auth_headers):
    """验证报工必须填写内容或关联记录。"""
    response = client.post(
        API,
        json={"work_date": "2026-04-11", "days": 1},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_worklog_must_use_half_day_precision(client, auth_headers):
    """验证报工工时必须使用半天精度。"""
    item = _create_item(client, auth_headers)
    response = client.post(
        API,
        json={"item_id": item["id"], "work_date": "2026-04-11", "days": 0.1},
        headers=auth_headers,
    )
    assert response.status_code == 422

    worklog = _add_worklog(client, auth_headers, item["id"], 1, "2026-04-11")
    updated = client.patch(f"{API}/{worklog['id']}", json={"days": 1.1}, headers=auth_headers)
    assert updated.status_code == 422


def test_linked_worklog_project_must_match_item(client, auth_headers, project):
    """验证关联报工的项目必须与记录一致。"""
    item = _create_item(client, auth_headers, project_id=project.id)
    other = client.post(
        "/api/v1/ledger/projects",
        json={"name": "另一个项目"},
        headers=auth_headers,
    )
    assert other.status_code == 201, other.text

    denied = client.post(
        API,
        json={
            "item_id": item["id"],
            "project_id": other.json()["id"],
            "work_date": "2026-04-11",
            "days": 1,
        },
        headers=auth_headers,
    )
    assert denied.status_code == 400
    assert denied.json()["detail"] == "关联工时的项目必须与记录所属项目一致"

    worklog = _add_worklog(client, auth_headers, item["id"], 1, "2026-04-11")
    changed = client.patch(
        f"{API}/{worklog['id']}",
        json={"project_id": other.json()["id"]},
        headers=auth_headers,
    )
    assert changed.status_code == 400
    assert changed.json()["detail"] == "关联工时的项目必须与记录所属项目一致"


def test_summary_groups_by_month_user_and_project(client, auth_headers, db_session, admin_user, project):
    """验证报工汇总按月份、人员和项目分组。"""
    other = User(
        username="lisi",
        display_name="李四",
        hashed_password=hash_password("lisi123"),
    )
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)

    item = _create_item(client, auth_headers, project_id=project.id)
    _add_worklog(client, auth_headers, item["id"], 2, "2026-03-05")
    _add_worklog(client, auth_headers, item["id"], 3, "2026-04-06")
    _add_worklog(client, auth_headers, item["id"], 1.5, "2026-04-07", user_id=other.id)

    summary = client.get(f"{API}/summary", headers=auth_headers).json()
    assert summary["total_days"] == 6.5
    assert summary["total_count"] == 3
    assert summary["item_count"] == 1

    by_user = {row["label"]: row["days"] for row in summary["by_user"]}
    assert by_user == {"管理员": 5.0, "李四": 1.5}

    by_month = {row["key"]: row["days"] for row in summary["by_month"]}
    assert by_month == {"2026-03": 2.0, "2026-04": 4.5}
    assert summary["by_month"][0]["label"] == "2026年4月"

    by_project = {row["label"]: row["days"] for row in summary["by_project"]}
    assert by_project == {project.name: 6.5}


def test_report_and_excel_export(client, auth_headers):
    """验证报工报表和 Excel 导出。"""
    item = _create_item(client, auth_headers, title="回收站加清空按钮")
    _add_worklog(client, auth_headers, item["id"], 2, "2026-04-02")

    report = client.get(f"{API}/report", params={"month": "2026-04"}, headers=auth_headers).json()
    assert report["total_days"] == 2.0
    assert report["total_items"] == 1
    assert "回收站加清空按钮" in report["text"]
    assert "2.0 人天" in report["text"]
    assert report["groups"][0]["user"]["display_name"] == "管理员"
    assert report["groups"][0]["entries"][0]["code"] == item["code"]

    export = client.get(f"{API}/export", params={"month": "2026-04"}, headers=auth_headers)
    assert export.status_code == 200
    assert export.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    worksheet = load_workbook(BytesIO(export.content)).active
    headers = [cell.value for cell in worksheet[1]]
    assert headers == [
        "报工日期",
        "月份",
        "报工人",
        "记录编号",
        "标题",
        "工作内容",
        "项目",
        "归属部门",
        "人天",
        "类别",
        "说明",
    ]
    rows = list(worksheet.iter_rows(min_row=2, values_only=True))
    assert any(row[4] == "回收站加清空按钮" and row[8] == 2 for row in rows)


def test_worklog_export_escapes_formulas_and_reports_truncation(
    client,
    auth_headers,
    monkeypatch,
):
    """验证报工导出会转义公式并提示截断。"""
    created = client.post(
        API,
        json={
            "title": "=2+2",
            "content": "@SUM(A1:A2)",
            "work_date": "2026-04-02",
            "days": 1,
        },
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text

    export = client.get(f"{API}/export", params={"month": "2026-04"}, headers=auth_headers)
    assert export.status_code == 200
    worksheet = load_workbook(BytesIO(export.content)).active
    assert worksheet.cell(row=2, column=5).value == "'=2+2"
    assert worksheet.cell(row=2, column=6).value == "'@SUM(A1:A2)"

    from app.services.ledger import worklog as worklog_service

    monkeypatch.setattr(worklog_service, "count_all_worklogs", lambda *args, **kwargs: 9)
    truncated = client.get(f"{API}/export", params={"month": "2026-04"}, headers=auth_headers)
    assert truncated.headers["X-Total-Count"] == "9"
    assert truncated.headers["X-Truncated"] == "true"


def test_worklog_title_is_separate_from_content(client, auth_headers):
    """验证报工标题与内容分别保存。"""
    created = client.post(
        API,
        json={
            "title": "借阅流程联调",
            "content": "补齐借阅审批与归还状态同步",
            "work_date": "2026-04-11",
            "days": 1,
        },
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["title"] == "借阅流程联调"
    assert body["content"] == "补齐借阅审批与归还状态同步"

    report = client.get(f"{API}/report", params={"month": "2026-04"}, headers=auth_headers).json()
    assert report["groups"][0]["entries"][0]["title"] == "借阅流程联调"


def test_item_detail_exposes_estimate_and_actual(client, auth_headers):
    """验证记录详情同时返回估点和实际工时。"""
    item = _create_item(client, auth_headers, estimated_days=3)
    _add_worklog(client, auth_headers, item["id"], 3.5, "2026-04-08")

    detail = client.get(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).json()
    assert detail["estimated_days"] == 3.0
    assert detail["actual_days"] == 3.5
    assert detail["worklog_count"] == 1


def test_update_and_delete_worklog(client, auth_headers):
    """验证报工可以修改和删除。"""
    item = _create_item(client, auth_headers)
    worklog = _add_worklog(client, auth_headers, item["id"], 1, "2026-04-09")

    updated = client.patch(f"{API}/{worklog['id']}", json={"days": 2.5}, headers=auth_headers)
    assert updated.status_code == 200
    assert updated.json()["days"] == 2.5

    removed = client.delete(f"{API}/{worklog['id']}", headers=auth_headers)
    assert removed.status_code == 204
    assert client.get(API, headers=auth_headers).json()["total"] == 0


def test_batch_delete_worklogs(client, auth_headers):
    """验证报工支持批量删除。"""
    item = _create_item(client, auth_headers)
    first = _add_worklog(client, auth_headers, item["id"], 1, "2026-04-09")
    second = _add_worklog(client, auth_headers, item["id"], 0.5, "2026-04-10")
    _add_worklog(client, auth_headers, item["id"], 1.5, "2026-04-11")

    response = client.post(
        f"{API}/batch-delete",
        json={"ids": [first["id"], second["id"], 999999]},
        headers=auth_headers,
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 2, "missing": [999999]}
    listed = client.get(API, headers=auth_headers).json()
    assert listed["total"] == 1
    assert listed["items"][0]["work_date"] == "2026-04-11"


def test_report_can_limit_to_selected_worklogs(client, auth_headers):
    """验证报工报表可以只统计选中的报工。"""
    item = _create_item(client, auth_headers)
    first = _add_worklog(client, auth_headers, item["id"], 1, "2026-04-09")
    second = _add_worklog(client, auth_headers, item["id"], 0.5, "2026-04-10")
    _add_worklog(client, auth_headers, item["id"], 2, "2026-04-11")

    report = client.get(
        f"{API}/report",
        params=[
            ("ids", first["id"]),
            ("ids", second["id"]),
            ("month", "2026-04"),
        ],
        headers=auth_headers,
    ).json()

    assert report["total_days"] == 1.5
    assert report["total_items"] == 1
    assert report["groups"][0]["days"] == 1.5
    assert report["groups"][0]["entries"][0]["worklog_count"] == 2
    entry_worklogs = report["groups"][0]["entries"][0]["worklogs"]
    assert [row["id"] for row in entry_worklogs] == [second["id"], first["id"]]


def test_worklog_rejects_unknown_item_and_bad_month(client, auth_headers):
    """验证报工会拒绝未知记录和非法月份。"""
    missing = client.post(API, json={"item_id": 9999, "work_date": "2026-04-01", "days": 1}, headers=auth_headers)
    assert missing.status_code == 404

    bad_month = client.get(API, params={"month": "2026/04"}, headers=auth_headers)
    assert bad_month.status_code == 422
