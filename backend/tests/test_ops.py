"""运维档案：单位、部署、密码审计、锁定审批、回收站与附件。"""

import io
from datetime import timedelta
from urllib.parse import unquote

import pytest
from factories import create_dept as _create_dept
from factories import create_user as _create_user
from factories import login as _login
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import get_storage
from app.db.base import utcnow
from app.models import (
    Menu,
    OpsAttachment,
    OpsChangeLog,
    OpsDatabase,
    OpsDeleteRequest,
    OpsDeployment,
    OpsPurgeRecord,
    OpsServer,
    OpsUnit,
    Role,
    User,
)
from app.schemas.ops.delete_request import OpsDeleteRequestCreate
from app.services.ops import attachment as attachment_service
from app.services.ops.unit import restore_unit
from app.services.ops.unit.deletion import cleanup_purge_files, create_delete_request, purge_due_units, purge_units
from app.services.ops.unit.query import get_unit

UNITS_API = "/api/v1/ops/units"


def _unit_payload(code: str, **overrides) -> dict:
    """构造单位请求，非关键字段留空走默认值。"""
    return {
        "code": code,
        "name": f"单位 {code}",
        "unit_type": "client",
        "status": "active",
        **overrides,
    }


def _create_unit(client, headers, code: str, **overrides) -> dict:
    """创建单位并返回详情。"""
    response = client.post(UNITS_API, json=_unit_payload(code, **overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _create_server(client, headers, unit_id: int, **overrides) -> dict:
    """创建服务器。"""
    payload = {
        "name": "生产主服务器",
        "environment_type": "production",
        "server_type": "vm",
        "host": "10.0.0.1",
        "ssh_port": 22,
        "login_username": "root",
        "secret": "server-secret-v1",
        "status": "running",
        **overrides,
    }
    response = client.post(f"{UNITS_API}/{unit_id}/servers", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _create_database(client, headers, unit_id: int, **overrides) -> dict:
    """创建数据库连接。"""
    payload = {
        "name": "业务库",
        "db_type": "postgresql",
        "host": "db.internal",
        "port": 5432,
        "database_name": "business",
        "username": "tracehub",
        "secret": "database-secret-v1",
        "status": "running",
        **overrides,
    }
    response = client.post(f"{UNITS_API}/{unit_id}/databases", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _create_deployment(client, headers, server_id: int, database_ids: list[int], **overrides) -> dict:
    """创建程序部署并关联数据库。"""
    payload = {
        "app_name": "TraceHub",
        "app_version": "1.2.0",
        "install_path": "/opt/tracehub",
        "deployed_at": "2026-11-12T06:30:00Z",
        "status": "running",
        "database_ids": database_ids,
        **overrides,
    }
    response = client.post(
        f"/api/v1/ops/servers/{server_id}/deployments",
        json=payload,
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_role(client, headers, role_name: str, menu_ids: list[int], data_scope: str = "1") -> dict:
    """创建测试角色并授权菜单。"""
    response = client.post(
        "/api/v1/system/roles",
        json={"role_name": role_name, "role_sort": 20, "status": "0"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    role = response.json()
    assigned = client.put(
        f"/api/v1/system/roles/{role['id']}/permissions",
        json={
            "data_scope": data_scope,
            "menu_check_strictly": True,
            "dept_check_strictly": True,
            "menu_ids": menu_ids,
            "dept_ids": [],
        },
        headers=headers,
    )
    assert assigned.status_code == 200, assigned.text
    return assigned.json()


def _menu_ids(db_session, *, permissions: set[str] | None = None) -> list[int]:
    """返回运维页面及其父链，并按需加入按钮权限。"""
    menus = list(db_session.execute(select(Menu)).scalars())
    by_id = {menu.id: menu for menu in menus}
    page = next(menu for menu in menus if menu.route_name == "ops_units")
    selected = {page.id}
    parent_id = page.parent_id
    while parent_id is not None:
        selected.add(parent_id)
        parent = by_id.get(parent_id)
        parent_id = parent.parent_id if parent else None
    for menu in menus:
        if permissions and menu.perms in permissions:
            selected.add(menu.id)
    return sorted(selected)


def test_ops_unit_code_is_optional(client, auth_headers):
    """单位编码不填也能创建，多个空编码互不冲突，编辑时可补填或清空。"""
    first = client.post(UNITS_API, json={"name": "无编码单位一"}, headers=auth_headers)
    assert first.status_code == 201, first.text
    assert first.json()["code"] is None

    second = client.post(UNITS_API, json={"name": "无编码单位二"}, headers=auth_headers)
    assert second.status_code == 201, second.text
    assert second.json()["code"] is None

    blank = client.post(UNITS_API, json={"name": "空字符串编码单位", "code": ""}, headers=auth_headers)
    assert blank.status_code == 201, blank.text
    assert blank.json()["code"] is None

    filled = client.patch(
        f"{UNITS_API}/{first.json()['id']}",
        json={"code": "OPTIONAL"},
        headers=auth_headers,
    )
    assert filled.status_code == 200, filled.text
    assert filled.json()["code"] == "OPTIONAL"

    cleared = client.patch(
        f"{UNITS_API}/{first.json()['id']}",
        json={"code": None},
        headers=auth_headers,
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["code"] is None


def test_ops_unit_server_deployment_database_and_change_log(client, auth_headers):
    """验证单位到服务器、部署、数据库的完整建档和字段级变更。"""
    unit = _create_unit(client, auth_headers, "ACME")
    server = _create_server(client, auth_headers, unit["id"])
    assert server["has_secret"] is True
    assert server["secret_masked"]
    assert server["secret_masked"] != "server-secret-v1"

    revealed = client.post(
        f"/api/v1/ops/servers/{server['id']}/secret/reveal",
        headers=auth_headers,
    )
    assert revealed.status_code == 200, revealed.text
    assert revealed.json()["secret"] == "server-secret-v1"
    assert revealed.headers["cache-control"] == "no-store"

    database = _create_database(client, auth_headers, unit["id"], server_id=server["id"])
    deployment = _create_deployment(client, auth_headers, server["id"], [database["id"]])
    assert deployment["database_ids"] == [database["id"]]

    updated = client.patch(
        f"/api/v1/ops/servers/{server['id']}",
        json={"host": "10.0.0.2", "secret": "new-server-secret-v1"},
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["host"] == "10.0.0.2"

    all_deployments = client.get(f"{UNITS_API}/{unit['id']}/deployments", headers=auth_headers)
    assert all_deployments.status_code == 200, all_deployments.text
    assert [item["app_name"] for item in all_deployments.json()] == ["TraceHub"]

    changes = client.get(f"{UNITS_API}/{unit['id']}/changes", headers=auth_headers)
    assert changes.status_code == 200, changes.text
    rows = changes.json()
    host_change = next(row for row in rows if row["field"] == "host")
    assert host_change["old_value"] == "10.0.0.1"
    assert host_change["new_value"] == "10.0.0.2"
    secret_change = next(row for row in rows if row["field"] == "secret")
    assert secret_change["is_secret"] is True
    assert secret_change["old_value"] is None
    assert secret_change["new_value"] == "密码已修改"
    assert all("server-secret-v1" not in (row["old_value"] or "") + (row["new_value"] or "") for row in rows)

    unit_detail = client.get(f"{UNITS_API}/{unit['id']}", headers=auth_headers)
    assert unit_detail.status_code == 200, unit_detail.text
    assert unit_detail.json()["server_count"] == 1
    assert unit_detail.json()["deployment_count"] == 1
    assert unit_detail.json()["database_count"] == 1

    by_database_type = client.get(
        UNITS_API,
        params={"database_type": "postgresql"},
        headers=auth_headers,
    )
    assert by_database_type.status_code == 200, by_database_type.text
    assert by_database_type.json()["total"] == 1
    by_other_database_type = client.get(
        UNITS_API,
        params={"database_type": "mysql"},
        headers=auth_headers,
    )
    assert by_other_database_type.status_code == 200, by_other_database_type.text
    assert by_other_database_type.json()["total"] == 0


def test_ops_lock_approval_recycle_restore_and_purge_certificate(client, auth_headers, db_session):
    """验证锁定只阻止删除、审批进回收站、恢复和彻底删除凭证。"""
    unit = _create_unit(client, auth_headers, "LOCKED")
    server = _create_server(client, auth_headers, unit["id"])

    locked = client.post(
        f"{UNITS_API}/{unit['id']}/lock",
        json={"reason": "上线后冻结删除"},
        headers=auth_headers,
    )
    assert locked.status_code == 200, locked.text
    assert locked.json()["is_locked"] is True

    editable = client.patch(
        f"{UNITS_API}/{unit['id']}",
        json={"name": "锁定后仍可修改"},
        headers=auth_headers,
    )
    assert editable.status_code == 200, editable.text
    assert editable.json()["name"] == "锁定后仍可修改"

    rejected_delete = client.delete(f"{UNITS_API}/{unit['id']}", headers=auth_headers)
    assert rejected_delete.status_code == 400
    assert "提交删除申请" in rejected_delete.json()["detail"]

    requested = client.post(
        f"{UNITS_API}/{unit['id']}/delete-requests",
        json={"reason": "客户合同终止"},
        headers=auth_headers,
    )
    assert requested.status_code == 201, requested.text
    request_id = requested.json()["id"]

    frozen = client.patch(
        f"/api/v1/ops/servers/{server['id']}",
        json={"host": "10.0.0.9"},
        headers=auth_headers,
    )
    assert frozen.status_code == 409

    approved = client.post(
        f"/api/v1/ops/delete-requests/{request_id}/approve",
        json={"note": "已核对"},
        headers=auth_headers,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["is_self_approved"] is True

    trash = client.get(UNITS_API, params={"deleted": "true"}, headers=auth_headers)
    assert trash.status_code == 200, trash.text
    assert trash.json()["total"] == 1
    assert trash.json()["items"][0]["purge_after"]

    restored = client.post(f"{UNITS_API}/{unit['id']}/restore", headers=auth_headers)
    assert restored.status_code == 200, restored.text
    assert restored.json()["deleted_at"] is None

    requested_again = client.post(
        f"{UNITS_API}/{unit['id']}/delete-requests",
        json={"reason": "再次申请删除"},
        headers=auth_headers,
    )
    assert requested_again.status_code == 201, requested_again.text
    request_id = requested_again.json()["id"]
    approved_again = client.post(
        f"/api/v1/ops/delete-requests/{request_id}/approve",
        json={},
        headers=auth_headers,
    )
    assert approved_again.status_code == 200, approved_again.text

    purged = client.post(
        f"{UNITS_API}/purge",
        json={"ids": [unit["id"]], "purge_all": False},
        headers=auth_headers,
    )
    assert purged.status_code == 200, purged.text
    assert purged.json() == {"purged": 1, "missing": []}

    db_session.expire_all()
    assert db_session.get(OpsUnit, unit["id"]) is None
    record = db_session.execute(select(OpsPurgeRecord)).scalar_one()
    assert record.unit_name_snapshot == "锁定后仍可修改"
    assert record.requester_name == "管理员"
    assert record.reviewer_name == "管理员"
    assert record.is_self_approved is True
    assert record.attachment_count == 0
    assert record.change_log_count > 0
    assert "server-secret-v1" not in " ".join(
        str(value)
        for value in (
            record.reason,
            record.review_note,
            record.unit_code_snapshot,
            record.unit_name_snapshot,
        )
    )
    assert db_session.execute(select(OpsChangeLog)).first() is None


def test_purge_records_respect_data_scope(client, auth_headers, db_session, admin_user):
    """删除凭证按删除前的单位归属裁剪，范围外账号不能看到他人客户信息。"""
    from app.core.security import create_access_token

    unit = _create_unit(client, auth_headers, "HIDDEN-PURGE", name="范围外保密客户")
    assert client.delete(f"{UNITS_API}/{unit['id']}", headers=auth_headers).status_code == 204
    purged = client.post(f"{UNITS_API}/purge", json={"ids": [unit["id"]]}, headers=auth_headers)
    assert purged.status_code == 200, purged.text

    role = Role(role_name="凭证读者", role_key="purgereader", status="0", data_scope="5")
    role.menus = list(admin_user.roles[0].menus)
    actor = User(
        username="purge-reader",
        display_name="范围外读者",
        hashed_password="unused",
        dept_id=admin_user.dept_id,
        roles=[role],
    )
    db_session.add(actor)
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}

    hidden = client.get("/api/v1/ops/purge-records", headers=headers)
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["total"] == 0
    visible = client.get("/api/v1/ops/purge-records", headers=auth_headers)
    assert visible.status_code == 200, visible.text
    assert visible.json()["items"][0]["unit_name_snapshot"] == "范围外保密客户"


@pytest.mark.parametrize("kind", ["deployment", "database"])
def test_restore_child_requires_active_server(client, auth_headers, kind):
    """父服务器在回收站时，子资源不能恢复成活动状态。"""
    unit = _create_unit(client, auth_headers, f"RESTORE-{kind}")
    server = _create_server(client, auth_headers, unit["id"])
    if kind == "deployment":
        child = _create_deployment(client, auth_headers, server["id"], [])
        collection = "deployments"
    else:
        child = _create_database(client, auth_headers, unit["id"], server_id=server["id"])
        collection = "databases"

    assert client.delete(f"/api/v1/ops/{collection}/{child['id']}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/v1/ops/servers/{server['id']}", headers=auth_headers).status_code == 204
    restored = client.post(f"/api/v1/ops/{collection}/{child['id']}/restore", headers=auth_headers)
    assert restored.status_code == 400, restored.text
    assert "服务器" in restored.json()["detail"]


def test_deployment_rejects_outside_deployer(client, auth_headers, db_session, admin_user):
    """部署人必须落在操作者当前数据范围内。"""
    from app.core.security import create_access_token

    role = Role(role_name="范围部署人", role_key="deployscope", status="0", data_scope="5")
    role.menus = list(admin_user.roles[0].menus)
    actor = User(
        username="deploy-scope",
        display_name="范围账号",
        hashed_password="unused",
        dept_id=admin_user.dept_id,
        roles=[role],
    )
    outsider = User(
        username="hidden-worker",
        display_name="范围外部署人",
        hashed_password="unused",
        dept_id=admin_user.dept_id,
    )
    db_session.add_all([actor, outsider])
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}
    unit = _create_unit(client, headers, "DEPLOY-SCOPE")
    server = _create_server(client, headers, unit["id"])

    rejected = client.post(
        f"/api/v1/ops/servers/{server['id']}/deployments",
        json={"app_name": "TraceHub", "deployer_id": outsider.id},
        headers=headers,
    )
    assert rejected.status_code == 400, rejected.text
    assert "数据范围" in rejected.json()["detail"]


def test_ops_delete_approval_keeps_related_data_until_purge(client, auth_headers, db_session):
    """审批通过只把单位移入回收站，关联数据保留到彻底删除。"""
    unit = _create_unit(client, auth_headers, "APPROVAL-KEEP")
    server = _create_server(client, auth_headers, unit["id"])
    database = _create_database(client, auth_headers, unit["id"], server_id=server["id"])
    deployment = _create_deployment(client, auth_headers, server["id"], [database["id"]])
    attachment = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files={"files": ("运维说明.md", io.BytesIO(b"# server notes"), "text/markdown")},
        headers=auth_headers,
    )
    assert attachment.status_code == 201, attachment.text

    client.post(f"{UNITS_API}/{unit['id']}/lock", json={}, headers=auth_headers)
    requested = client.post(
        f"{UNITS_API}/{unit['id']}/delete-requests",
        json={"reason": "审批保留关联数据"},
        headers=auth_headers,
    )
    assert requested.status_code == 201, requested.text
    approved = client.post(
        f"/api/v1/ops/delete-requests/{requested.json()['id']}/approve",
        json={},
        headers=auth_headers,
    )
    assert approved.status_code == 200, approved.text
    db_session.expire_all()
    recycled = db_session.get(OpsUnit, unit["id"])
    assert recycled is not None
    assert recycled.purge_after is not None
    assert recycled.purge_after > utcnow()

    trash = client.get(
        UNITS_API,
        params={"deleted": "true"},
        headers=auth_headers,
    )
    assert trash.status_code == 200, trash.text
    trash_unit = next(item for item in trash.json()["items"] if item["id"] == unit["id"])
    assert trash_unit["server_count"] == 1
    assert trash_unit["deployment_count"] == 1
    assert trash_unit["database_count"] == 1

    detail = client.get(
        f"{UNITS_API}/{unit['id']}",
        params={"include_deleted": "true"},
        headers=auth_headers,
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["server_count"] == 1
    assert detail.json()["deployment_count"] == 1
    assert detail.json()["database_count"] == 1

    for path, expected in (
        (f"{UNITS_API}/{unit['id']}/servers", server["id"]),
        (f"{UNITS_API}/{unit['id']}/deployments", deployment["id"]),
        (f"{UNITS_API}/{unit['id']}/databases", database["id"]),
        (f"{UNITS_API}/{unit['id']}/attachments", attachment.json()[0]["id"]),
    ):
        listed = client.get(path, params={"include_deleted": "true"}, headers=auth_headers)
        assert listed.status_code == 200, listed.text
        assert [item["id"] for item in listed.json()] == [expected]

    for path, expected in (
        (f"{UNITS_API}/{unit['id']}/servers", server["id"]),
        (f"{UNITS_API}/{unit['id']}/deployments", deployment["id"]),
        (f"{UNITS_API}/{unit['id']}/databases", database["id"]),
        (f"{UNITS_API}/{unit['id']}/attachments", attachment.json()[0]["id"]),
    ):
        listed = client.get(path, headers=auth_headers)
        assert listed.status_code == 200, listed.text
        assert [item["id"] for item in listed.json()] == [expected]

    restored = client.post(f"{UNITS_API}/{unit['id']}/restore", headers=auth_headers)
    assert restored.status_code == 200, restored.text
    assert restored.json()["server_count"] == 1
    assert restored.json()["deployment_count"] == 1
    assert restored.json()["database_count"] == 1

    client.post(f"{UNITS_API}/{unit['id']}/lock", json={}, headers=auth_headers)
    requested_again = client.post(
        f"{UNITS_API}/{unit['id']}/delete-requests",
        json={"reason": "验证彻底删除"},
        headers=auth_headers,
    )
    client.post(
        f"/api/v1/ops/delete-requests/{requested_again.json()['id']}/approve",
        json={},
        headers=auth_headers,
    )
    purged = client.post(
        f"{UNITS_API}/purge",
        json={"ids": [unit["id"]], "purge_all": False},
        headers=auth_headers,
    )
    assert purged.status_code == 200, purged.text

    db_session.expire_all()
    assert db_session.get(OpsUnit, unit["id"]) is None
    assert db_session.execute(select(OpsServer)).first() is None
    assert db_session.execute(select(OpsDeployment)).first() is None
    assert db_session.execute(select(OpsDatabase)).first() is None


def test_ops_delete_request_result_notifies_requester(client, auth_headers, db_session):
    """验证管理员驳回后申请人收到未读通知，查看后标记已读。"""
    dept = _create_dept(client, auth_headers, "运维通知部")
    role = _create_role(
        client,
        auth_headers,
        "运维申请员",
        _menu_ids(
            db_session,
            permissions={"ops:unit:add", "ops:unit:lock", "ops:unit:remove"},
        ),
    )
    requester = _create_user(client, auth_headers, "ops-requester", [role["id"]], dept["id"])
    requester_headers = _login(client, "ops-requester")
    unit = _create_unit(client, requester_headers, "NOTICE")

    locked = client.post(f"{UNITS_API}/{unit['id']}/lock", json={}, headers=requester_headers)
    assert locked.status_code == 200, locked.text
    requested = client.post(
        f"{UNITS_API}/{unit['id']}/delete-requests",
        json={"reason": "申请删除复核"},
        headers=requester_headers,
    )
    assert requested.status_code == 201, requested.text

    rejected = client.post(
        f"/api/v1/ops/delete-requests/{requested.json()['id']}/reject",
        json={"note": "资料仍在用，暂不删除"},
        headers=auth_headers,
    )
    assert rejected.status_code == 200, rejected.text

    notices = client.get("/api/v1/ops/delete-requests/notices", headers=requester_headers)
    assert notices.status_code == 200, notices.text
    assert notices.json()["total"] == 1
    notice = notices.json()["items"][0]
    assert notice["status"] == "rejected"
    assert notice["requester_id"] == requester["id"]
    assert notice["review_note"] == "资料仍在用，暂不删除"
    assert notice["requester_read_at"] is None

    other_user_read = client.post(
        f"/api/v1/ops/delete-requests/{notice['id']}/read",
        headers=auth_headers,
    )
    assert other_user_read.status_code == 404

    marked = client.post(
        f"/api/v1/ops/delete-requests/{notice['id']}/read",
        headers=requester_headers,
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["requester_read_at"]
    remaining = client.get("/api/v1/ops/delete-requests/notices", headers=requester_headers)
    assert remaining.json()["total"] == 0

    self_unit = _create_unit(client, auth_headers, "SELF-NOTICE")
    client.post(f"{UNITS_API}/{self_unit['id']}/lock", json={}, headers=auth_headers)
    self_request = client.post(
        f"{UNITS_API}/{self_unit['id']}/delete-requests",
        json={"reason": "管理员自批"},
        headers=auth_headers,
    )
    assert self_request.status_code == 201, self_request.text
    self_approved = client.post(
        f"/api/v1/ops/delete-requests/{self_request.json()['id']}/approve",
        json={},
        headers=auth_headers,
    )
    assert self_approved.status_code == 200, self_approved.text
    self_notices = client.get("/api/v1/ops/delete-requests/notices", headers=auth_headers)
    assert self_notices.status_code == 200, self_notices.text
    assert self_notices.json()["total"] == 0


def test_ops_auto_cleanup_purges_due_units(client, auth_headers, db_session):
    """验证到期回收站单位由后台任务清理并生成系统凭证。"""
    unit = _create_unit(client, auth_headers, "DUE")
    deleted = client.delete(f"{UNITS_API}/{unit['id']}", headers=auth_headers)
    assert deleted.status_code == 204, deleted.text

    row = db_session.get(OpsUnit, unit["id"])
    row.purge_after = utcnow() - timedelta(minutes=1)
    db_session.commit()

    assert purge_due_units(db_session) == 1
    db_session.expire_all()
    assert db_session.get(OpsUnit, unit["id"]) is None
    record = db_session.execute(select(OpsPurgeRecord)).scalar_one()
    assert record.purged_by_name == "系统自动清理"
    assert record.purged_by_id is None


def test_ops_attachment_preview_recycle_and_type_guard(client, auth_headers):
    """验证附件预览、软删除、恢复以及高风险类型拦截。"""
    unit = _create_unit(client, auth_headers, "FILES")
    uploaded = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files={"files": ("运维说明.md", io.BytesIO(b"# server notes"), "text/markdown")},
        headers=auth_headers,
    )
    assert uploaded.status_code == 201, uploaded.text
    attachment = uploaded.json()[0]
    assert attachment["content_type"] == "text/markdown"

    preview = client.get(
        f"/api/v1/ops/attachments/{attachment['id']}/preview",
        headers=auth_headers,
    )
    assert preview.status_code == 200, preview.text
    assert preview.content == b"# server notes"
    assert preview.headers["content-security-policy"] == "sandbox"

    download = client.get(
        f"/api/v1/ops/attachments/{attachment['id']}/download",
        headers=auth_headers,
    )
    assert download.status_code == 200, download.text
    assert "filename*=UTF-8''" in download.headers["content-disposition"]
    assert "运维说明.md" in unquote(download.headers["content-disposition"])

    deleted = client.delete(
        f"/api/v1/ops/attachments/{attachment['id']}",
        headers=auth_headers,
    )
    assert deleted.status_code == 204, deleted.text
    listed = client.get(f"{UNITS_API}/{unit['id']}/attachments", headers=auth_headers)
    assert listed.json() == []
    with_deleted = client.get(
        f"{UNITS_API}/{unit['id']}/attachments",
        params={"include_deleted": "true"},
        headers=auth_headers,
    )
    assert len(with_deleted.json()) == 1

    restored = client.post(
        f"/api/v1/ops/attachments/{attachment['id']}/restore",
        headers=auth_headers,
    )
    assert restored.status_code == 200, restored.text

    svg_upload = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files={"files": ("payload.svg", io.BytesIO(b"<svg/>"), "image/svg+xml")},
        headers=auth_headers,
    )
    assert svg_upload.status_code == 201, svg_upload.text
    svg_preview = client.get(
        f"/api/v1/ops/attachments/{svg_upload.json()[0]['id']}/preview",
        headers=auth_headers,
    )
    assert svg_preview.status_code == 415
    svg_download = client.get(
        f"/api/v1/ops/attachments/{svg_upload.json()[0]['id']}/download",
        headers=auth_headers,
    )
    assert svg_download.status_code == 200
    assert svg_download.headers["content-disposition"].startswith("attachment")

    html_disguised = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files={"files": ("payload.html", io.BytesIO(b"<script/>"), "text/html")},
        headers=auth_headers,
    )
    assert html_disguised.status_code == 201, html_disguised.text
    html_preview = client.get(
        f"/api/v1/ops/attachments/{html_disguised.json()[0]['id']}/preview",
        headers=auth_headers,
    )
    assert html_preview.status_code == 415


def test_ops_attachment_office_preview(client, auth_headers):
    """验证 Word、Excel 和旧版 Office 文件可按原文件流在线预览。"""
    unit = _create_unit(client, auth_headers, "OFFICE-FILES")
    files = [
        (
            "files",
            (
                "部署方案.docx",
                io.BytesIO(b"PK\x03\x04docx"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
        ),
        (
            "files",
            (
                "旧版清单.xls",
                io.BytesIO(b"\xd0\xcf\x11\xe0xls"),
                "application/vnd.ms-excel",
            ),
        ),
    ]
    uploaded = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files=files,
        headers=auth_headers,
    )
    assert uploaded.status_code == 201, uploaded.text

    for attachment in uploaded.json():
        preview = client.get(
            f"/api/v1/ops/attachments/{attachment['id']}/preview",
            headers=auth_headers,
        )
        assert preview.status_code == 200, preview.text
        assert preview.headers["content-type"].startswith(attachment["content_type"])
        assert preview.headers["content-disposition"].startswith("inline")


def test_ops_attachment_multi_upload_is_atomic(
    client,
    auth_headers,
    db_session,
    tmp_path,
    monkeypatch,
):
    """验证多文件一次提交成功，且任一文件非法时整批回滚并清理文件。"""
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    unit = _create_unit(client, auth_headers, "MULTI-FILES")
    uploaded = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files=[
            ("files", ("部署说明.md", io.BytesIO(b"# deploy"), "text/markdown")),
            ("files", ("网络拓扑.png", io.BytesIO(b"png"), "image/png")),
        ],
        headers=auth_headers,
    )
    assert uploaded.status_code == 201, uploaded.text
    assert {item["filename"] for item in uploaded.json()} == {"部署说明.md", "网络拓扑.png"}
    assert len(list(get_storage().iter_objects("ops"))) == 2

    invalid = client.post(
        f"{UNITS_API}/{unit['id']}/attachments",
        files=[
            ("files", ("会被回滚.md", io.BytesIO(b"# rollback"), "text/markdown")),
            ("files", ("blocked.exe", io.BytesIO(b"exe"), "application/x-msdownload")),
        ],
        headers=auth_headers,
    )
    assert invalid.status_code == 415, invalid.text

    listed = client.get(
        f"{UNITS_API}/{unit['id']}/attachments",
        params={"include_deleted": "true"},
        headers=auth_headers,
    )
    assert {item["filename"] for item in listed.json()} == {"部署说明.md", "网络拓扑.png"}
    logs = db_session.execute(
        select(OpsChangeLog).where(
            OpsChangeLog.unit_id == unit["id"],
            OpsChangeLog.action == "attachment_add",
        )
    ).scalars()
    assert len(list(logs)) == 2
    assert len(list(get_storage().iter_objects("ops"))) == 2


def test_ops_data_scope_and_delete_request_visibility(client, auth_headers, db_session):
    """验证部门数据范围，以及非审批人只能看到自己提交的删除申请。"""
    dept_a = _create_dept(client, auth_headers, "运维一部")
    dept_b = _create_dept(client, auth_headers, "运维二部")
    unit_a = _create_unit(client, auth_headers, "SCOPE-A", dept_id=dept_a["id"])
    unit_b = _create_unit(client, auth_headers, "SCOPE-B", dept_id=dept_b["id"])
    unit_a2 = _create_unit(client, auth_headers, "SCOPE-A2", dept_id=dept_a["id"])

    role = _create_role(client, auth_headers, "运维只读", _menu_ids(db_session), data_scope="3")
    user_a = _create_user(client, auth_headers, "ops-a", [role["id"]], dept_a["id"])
    user_b = _create_user(client, auth_headers, "ops-b", [role["id"]], dept_a["id"])
    headers_a = _login(client, "ops-a")
    headers_b = _login(client, "ops-b")

    listed = client.get(UNITS_API, headers=headers_a)
    assert listed.status_code == 200, listed.text
    assert {item["id"] for item in listed.json()["items"]} == {unit_a["id"], unit_a2["id"]}

    for unit in (unit_a, unit_b, unit_a2):
        locked = client.post(
            f"{UNITS_API}/{unit['id']}/lock",
            json={},
            headers=auth_headers,
        )
        assert locked.status_code == 200, locked.text

    db_session.add_all(
        [
            OpsDeleteRequest(
                unit_id=unit_a["id"],
                requester_id=user_a["id"],
                requester_name="ops-a",
                reason="A 的申请",
                status="pending",
                requested_at=utcnow(),
            ),
            OpsDeleteRequest(
                unit_id=unit_a2["id"],
                requester_id=user_b["id"],
                requester_name="ops-b",
                reason="B 的申请",
                status="pending",
                requested_at=utcnow(),
            ),
        ]
    )
    db_session.commit()

    visible_to_b = client.get("/api/v1/ops/delete-requests", headers=headers_b)
    assert visible_to_b.status_code == 200, visible_to_b.text
    assert [item["requester_name"] for item in visible_to_b.json()["items"]] == ["ops-b"]

    visible_to_admin = client.get("/api/v1/ops/delete-requests", headers=auth_headers)
    assert visible_to_admin.status_code == 200, visible_to_admin.text
    assert {item["requester_name"] for item in visible_to_admin.json()["items"]} == {"ops-a", "ops-b"}


@pytest.mark.parametrize("scheduled", [True, False])
def test_purge_respects_restore_row_lock(client, auth_headers, db_session, admin_user, scheduled):
    """清理和恢复争用同一行，恢复事务提交后清理重新判断状态。"""
    unit_id = _create_unit(client, auth_headers, "RESTORE-LOCK")["id"]
    assert client.delete(f"{UNITS_API}/{unit_id}", headers=auth_headers).status_code == 204
    unit = db_session.get(OpsUnit, unit_id)
    unit.purge_after = utcnow() - timedelta(minutes=1)
    db_session.commit()
    locked = get_unit(db_session, unit_id, None, include_deleted=True, for_update=True)
    with Session(db_session.get_bind()) as other:
        other.execute(text("SET LOCAL lock_timeout = '100ms'"))
        actor = other.get(User, admin_user.id)
        with pytest.raises(OperationalError) as error:
            if scheduled:
                purge_due_units(other)
            else:
                purge_units(other, [unit_id], False, actor, None)
        assert error.value.orig.sqlstate == "55P03"
        other.rollback()
        restore_unit(db_session, locked, admin_user)
        if scheduled:
            assert purge_due_units(other) == 0
        else:
            assert purge_units(other, [unit_id], False, actor, None) == (0, [unit_id])
        assert other.get(OpsUnit, unit_id).deleted_at is None
        assert other.scalar(select(OpsPurgeRecord)) is None


def test_inflight_upload_cannot_write_after_delete_request(
    client, auth_headers, db_session, admin_user, monkeypatch, tmp_path
):
    """暂停上传以提交删除申请，恢复上传时应拒绝发布记录并清理文件。"""
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    unit_id = _create_unit(client, auth_headers, "UPLOAD-LOCK")["id"]
    route = f"{UNITS_API}/{unit_id}"
    assert client.post(route + "/lock", json={}, headers=auth_headers).status_code == 200
    original = attachment_service._write_upload
    actor_id = admin_user.id

    def request_before_publish(*args):
        result = original(*args)
        with Session(db_session.get_bind()) as other:
            unit = get_unit(other, unit_id, None, for_update=True)
            actor = other.get(User, actor_id)
            request = create_delete_request(other, unit, OpsDeleteRequestCreate(reason="审批冻结验收"), actor)
            assert request.status == "pending"
        return result

    monkeypatch.setattr(attachment_service, "_write_upload", request_before_publish)
    result = client.post(route + "/attachments", headers=auth_headers, files={"files": ("freeze.txt", b"test")})
    assert result.status_code == 409, result.text
    assert db_session.scalar(select(OpsAttachment)) is None
    assert not any(path.is_file() for path in tmp_path.rglob("*"))


def test_purge_persists_failed_attachment_cleanup(client, auth_headers, db_session, monkeypatch, tmp_path):
    """存储失败后从凭证重试，数据库已经删除的附件仍可清理。"""
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    unit_id = _create_unit(client, auth_headers, "CLEANUP-RETRY")["id"]
    route = f"{UNITS_API}/{unit_id}"
    uploaded = client.post(route + "/attachments", headers=auth_headers, files={"files": ("retry.txt", b"test")})
    assert uploaded.status_code == 201, uploaded.text
    key = db_session.scalar(select(OpsAttachment)).storage_key
    assert client.delete(route, headers=auth_headers).status_code == 204

    def temporarily_unavailable(*_args):
        raise OSError("模拟存储不可写")

    with monkeypatch.context() as patch:
        patch.setattr(type(get_storage()), "delete", temporarily_unavailable)
        purged = client.post(UNITS_API + "/purge", headers=auth_headers, json={"ids": [unit_id]})
        assert purged.status_code == 200, purged.text
    record = db_session.scalar(select(OpsPurgeRecord))
    assert record.pending_storage_keys == [key]
    assert get_storage().read_bytes(key) == b"test"
    assert cleanup_purge_files(db_session) == 1
    assert record.pending_storage_keys == []
    with pytest.raises(FileNotFoundError):
        get_storage().read_bytes(key)
    assert cleanup_purge_files(db_session) == 0
