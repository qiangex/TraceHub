"""记录增删改查与状态流转。"""

import io

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.services.ledger import item as item_service


def create_item(client, headers, **overrides):
    """创建测试用台账记录。"""
    payload = {"title": "登录页报错", "type": "issue", "priority": "high"}
    payload.update(overrides)
    response = client.post("/api/v1/ledger/items", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_item_returns_code_and_timeline(client, auth_headers, project):
    """验证创建记录后返回编号和初始化时间线。"""
    item = create_item(client, auth_headers, project_id=project.id, description="Safari 白屏")
    assert item["code"] == f"TH-{item['id']}"
    assert item["status"] == "pending"
    assert item["reporter"]["username"] == "admin"
    assert len(item["logs"]) == 1
    assert item["logs"][0]["kind"] == "system"


def test_rejects_unknown_project(client, auth_headers):
    """验证未知项目会被拒绝。"""
    response = client.post("/api/v1/ledger/items", json={"title": "x", "project_id": 999}, headers=auth_headers)
    assert response.status_code == 400


def test_update_item_logs_field_change(client, auth_headers):
    """验证修改记录会写入字段变更日志。"""
    item = create_item(client, auth_headers)
    response = client.patch(f"/api/v1/ledger/items/{item['id']}", json={"title": "改过的标题"}, headers=auth_headers)
    assert response.status_code == 200
    updated = response.json()
    assert updated["title"] == "改过的标题"
    assert any(log["kind"] == "field_change" for log in updated["logs"])
    change = updated["logs"][0]["meta"]["changes"][0]
    assert change == {
        "field": "title",
        "label": "标题",
        "from": "登录页报错",
        "to": "改过的标题",
        "truncated": False,
    }


def test_update_item_audit_resolves_people_and_dates(client, auth_headers, admin_user, project):
    """验证审计日志会把人员编号和日期转换为可读值。"""
    item = create_item(client, auth_headers)
    response = client.patch(
        f"/api/v1/ledger/items/{item['id']}",
        json={
            "project_id": project.id,
            "assignee_id": admin_user.id,
            "due_date": "2026-12-31",
            "estimated_days": 2.5,
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    changes = {entry["field"]: entry for entry in response.json()["logs"][0]["meta"]["changes"]}
    assert changes["project_id"]["from"] is None
    assert changes["project_id"]["to"] == project.name
    assert changes["assignee_id"]["to"] == admin_user.display_name
    assert changes["due_date"]["to"] == "2026-12-31"
    assert changes["estimated_days"]["to"] == "2.5"


def test_update_item_truncates_long_audit_values(client, auth_headers):
    """验证审计日志会截断过长的字段值。"""
    item = create_item(client, auth_headers, description="旧描述")
    response = client.patch(
        f"/api/v1/ledger/items/{item['id']}",
        json={"description": "新" * 300},
        headers=auth_headers,
    )
    assert response.status_code == 200
    change = response.json()["logs"][0]["meta"]["changes"][0]
    assert change["truncated"] is True
    assert len(change["to"]) == 201


def test_update_item_estimated_days(client, auth_headers):
    """估点必须真的能改：漏进 TRACKED_FIELDS 的话接口会静默丢字段，返回 200 但值不变。"""
    item = create_item(client, auth_headers, estimated_days=3)
    assert item["estimated_days"] == 3

    response = client.patch(f"/api/v1/ledger/items/{item['id']}", json={"estimated_days": 2.5}, headers=auth_headers)
    assert response.status_code == 200
    updated = response.json()
    assert updated["estimated_days"] == 2.5
    assert any(log["kind"] == "field_change" and "估点" in log["body"] for log in updated["logs"])


def test_estimate_must_use_half_day_precision(client, auth_headers):
    """验证估点必须使用半天精度。"""
    response = client.post(
        "/api/v1/ledger/items",
        json={"title": "精度非法", "estimated_days": 0.1},
        headers=auth_headers,
    )
    assert response.status_code == 422

    item = create_item(client, auth_headers, estimated_days=1)
    updated = client.patch(
        f"/api/v1/ledger/items/{item['id']}",
        json={"estimated_days": 1.1},
        headers=auth_headers,
    )
    assert updated.status_code == 422


def test_status_change_sets_completed_at(client, auth_headers):
    """验证状态流转为完成时会写入完成时间。"""
    item = create_item(client, auth_headers)
    response = client.post(f"/api/v1/ledger/items/{item['id']}/status", json={"to": "done"}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "done"
    assert body["completed_at"] is not None
    assert body["logs"][0]["kind"] == "status_change"
    assert body["logs"][0]["meta"] == {"from": "pending", "to": "done"}


def test_status_change_with_note(client, auth_headers):
    """验证状态流转可以附带说明。"""
    item = create_item(client, auth_headers)
    response = client.post(
        f"/api/v1/ledger/items/{item['id']}/status",
        json={"to": "on_hold", "note": "等客户确认"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["logs"][0]["body"] == "等客户确认"


def test_same_status_rejected(client, auth_headers):
    """验证重复设置相同状态会被拒绝。"""
    item = create_item(client, auth_headers)
    response = client.post(f"/api/v1/ledger/items/{item['id']}/status", json={"to": "pending"}, headers=auth_headers)
    assert response.status_code == 400


def test_soft_delete_and_restore(client, auth_headers):
    """验证删除进入回收站且可以恢复。"""
    item = create_item(client, auth_headers)
    assert client.delete(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).status_code == 404

    listed = client.get("/api/v1/ledger/items", headers=auth_headers).json()
    assert listed["total"] == 0
    listed = client.get("/api/v1/ledger/items?include_deleted=true", headers=auth_headers).json()
    assert listed["total"] == 1

    restored = client.post(f"/api/v1/ledger/items/{item['id']}/restore", headers=auth_headers)
    assert restored.status_code == 200
    assert restored.json()["id"] == item["id"]
    assert [log["body"] for log in restored.json()["logs"][:2]] == [
        "记录从回收站恢复",
        "记录移入回收站",
    ]


def test_archived_project_cannot_accept_new_items(client, auth_headers, project):
    """验证已归档项目不能新增记录。"""
    archived = client.patch(
        f"/api/v1/ledger/projects/{project.id}",
        json={"status": "archived"},
        headers=auth_headers,
    )
    assert archived.status_code == 200, archived.text

    response = client.post(
        "/api/v1/ledger/items",
        json={"title": "归档项目新记录", "project_id": project.id},
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "项目不存在"


def test_trash_view_only_returns_deleted(client, auth_headers):
    """回收站视图只看已删除的，不能把在库记录一起列出来。"""
    kept = create_item(client, auth_headers, title="还在库里的")
    removed = create_item(client, auth_headers, title="删掉的")
    assert client.delete(f"/api/v1/ledger/items/{removed['id']}", headers=auth_headers).status_code == 204

    trash = client.get("/api/v1/ledger/items?deleted=true", headers=auth_headers).json()
    assert trash["total"] == 1
    assert [entry["id"] for entry in trash["items"]] == [removed["id"]]

    # 默认列表仍然只看在库的
    listed = client.get("/api/v1/ledger/items", headers=auth_headers).json()
    assert [entry["id"] for entry in listed["items"]] == [kept["id"]]


def test_add_comment_updates_timeline(client, auth_headers):
    """验证添加评论会更新记录时间线。"""
    item = create_item(client, auth_headers)
    response = client.post(f"/api/v1/ledger/items/{item['id']}/logs", json={"body": "已联系客户"}, headers=auth_headers)
    assert response.status_code == 201
    assert response.json()["kind"] == "comment"

    logs = client.get(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).json()["logs"]
    assert len(logs) == 2
    # 时间线按时间倒序，最新一条在最前
    assert logs[0]["body"] == "已联系客户"


def test_missing_item_returns_404(client, auth_headers):
    """验证不存在的记录返回 404。"""
    assert client.get("/api/v1/ledger/items/99999", headers=auth_headers).status_code == 404


def test_pagination(client, auth_headers):
    """验证记录列表分页返回真实总数。"""
    for index in range(5):
        create_item(client, auth_headers, title=f"记录 {index}")

    page1 = client.get("/api/v1/ledger/items?page=1&pageSize=2", headers=auth_headers).json()
    assert page1["total"] == 5
    assert len(page1["items"]) == 2
    assert page1["pageSize"] == 2


def test_board_groups_by_status(client, auth_headers):
    """验证看板按状态分组。"""
    create_item(client, auth_headers, title="A")
    item = create_item(client, auth_headers, title="B")
    client.post(f"/api/v1/ledger/items/{item['id']}/status", json={"to": "in_progress"}, headers=auth_headers)

    columns = client.get("/api/v1/ledger/items/board?group_by=status", headers=auth_headers).json()
    by_key = {column["key"]: column for column in columns}
    assert len(by_key["pending"]["items"]) == 1
    assert by_key["pending"]["total"] == 1
    assert len(by_key["in_progress"]["items"]) == 1
    assert by_key["in_progress"]["total"] == 1
    assert by_key["done"]["total"] == 0  # 空列保留，看板不会忽隐忽现


def test_board_paginates_each_column_with_real_total(client, auth_headers):
    """验证看板每列独立分页并返回真实总数。"""
    for index in range(3):
        create_item(client, auth_headers, title=f"看板分页 {index}")

    first = client.get(
        "/api/v1/ledger/items/board?status=pending&page=1&pageSize=2",
        headers=auth_headers,
    )
    assert first.status_code == 200, first.text
    columns = first.json()
    assert len(columns) == 1
    assert columns[0]["key"] == "pending"
    assert columns[0]["total"] == 3
    assert len(columns[0]["items"]) == 2
    assert first.headers["X-Total-Count"] == "3"
    assert first.headers["X-Truncated"] == "true"

    second = client.get(
        "/api/v1/ledger/items/board?status=pending&page=2&pageSize=2",
        headers=auth_headers,
    )
    assert second.status_code == 200, second.text
    assert len(second.json()[0]["items"]) == 1
    assert second.json()[0]["total"] == 3


def test_sort_by_priority_uses_rank_not_alphabet(client, auth_headers):
    """点"优先级"表头是高频操作：必须按 高→中→低，不能按 high/low/medium 的字面值。"""
    for title, priority in (("低", "low"), ("高", "high"), ("中", "medium")):
        create_item(client, auth_headers, title=title, priority=priority)

    asc = client.get("/api/v1/ledger/items?sort=priority", headers=auth_headers).json()
    assert [item["priority"] for item in asc["items"]] == ["high", "medium", "low"]

    desc = client.get("/api/v1/ledger/items?sort=-priority", headers=auth_headers).json()
    assert [item["priority"] for item in desc["items"]] == ["low", "medium", "high"]


def test_sort_by_title(client, auth_headers):
    """验证记录列表支持按标题排序。"""
    for title in ("C 任务", "A 任务", "B 任务"):
        create_item(client, auth_headers, title=title)

    response = client.get("/api/v1/ledger/items?sort=title", headers=auth_headers)
    assert response.status_code == 200
    assert [item["title"] for item in response.json()["items"]] == ["A 任务", "B 任务", "C 任务"]


def test_item_attachment_preview_inline_and_type_guard(client, auth_headers):
    """记录附件预览必须内嵌返回，且 SVG 等高危类型只能下载。"""
    item = create_item(client, auth_headers)
    uploaded = client.post(
        f"/api/v1/ledger/items/{item['id']}/attachments",
        files={"file": ("排查记录.md", io.BytesIO(b"# notes"), "text/markdown")},
        headers=auth_headers,
    )
    assert uploaded.status_code == 201, uploaded.text
    attachment = uploaded.json()

    preview = client.get(
        f"/api/v1/ledger/attachments/{attachment['id']}/preview",
        headers=auth_headers,
    )
    assert preview.status_code == 200, preview.text
    assert preview.content == b"# notes"
    assert preview.headers["content-type"].startswith("text/markdown")
    assert preview.headers["content-disposition"].startswith("inline")
    assert preview.headers["cache-control"] == "no-store"
    assert preview.headers["x-content-type-options"] == "nosniff"
    assert preview.headers["content-security-policy"] == "sandbox"

    svg_upload = client.post(
        f"/api/v1/ledger/items/{item['id']}/attachments",
        files={"file": ("payload.svg", io.BytesIO(b"<svg/>"), "image/svg+xml")},
        headers=auth_headers,
    )
    assert svg_upload.status_code == 201, svg_upload.text
    svg_preview = client.get(
        f"/api/v1/ledger/attachments/{svg_upload.json()['id']}/preview",
        headers=auth_headers,
    )
    assert svg_preview.status_code == 415

    svg_download = client.get(
        f"/api/v1/ledger/attachments/{svg_upload.json()['id']}/download",
        headers=auth_headers,
    )
    assert svg_download.status_code == 200
    assert svg_download.headers["content-disposition"].startswith("attachment")


def test_purge_and_restore_lock_same_recycled_item(client, auth_headers, db_session, admin_user):
    """清理请求必须等待恢复事务并重新匹配回收站范围。"""
    item_id = create_item(client, auth_headers)["id"]
    route = f"/api/v1/ledger/items/{item_id}"
    assert client.delete(route, headers=auth_headers).status_code == 204
    locked = item_service.get_item(db_session, item_id, include_deleted=True, for_update=True)
    with Session(db_session.get_bind()) as other:
        other.execute(text("SET LOCAL lock_timeout = '100ms'"))
        with pytest.raises(OperationalError) as error:
            item_service.purge_items(other, [item_id], False)
        assert error.value.orig.sqlstate == "55P03"
        other.rollback()
        item_service.restore(db_session, locked, admin_user)
        assert item_service.purge_items(other, [item_id], False) == (0, [item_id])
        assert item_service.get_item(other, item_id).deleted_at is None
    assert client.post(route + "/restore", headers=auth_headers).status_code == 409
