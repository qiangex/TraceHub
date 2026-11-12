"""批量操作与 Excel 导出。"""

from datetime import date, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import func, select

from app.models import Attachment, Item


def create_item(client, headers, **overrides):
    """创建用于批量操作的台账记录。"""
    payload = {"title": "记录", "type": "requirement"}
    payload.update(overrides)
    response = client.post("/api/v1/ledger/items", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def make_tag(client, headers, name="性能", color="#2563eb"):
    """创建测试标签。"""
    response = client.post("/api/v1/ledger/tags", json={"name": name, "color": color}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def make_project(client, headers, name="批量项目"):
    """创建测试项目。"""
    response = client.post("/api/v1/ledger/projects", json={"name": name}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


class TestBatchUpdate:
    """批量修改记录字段的接口行为。"""
    def test_batch_change_status(self, client, auth_headers):
        """验证批量修改状态并统一写入完成时间。"""
        first = create_item(client, auth_headers, title="A")
        second = create_item(client, auth_headers, title="B")

        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [first["id"], second["id"]], "status": "in_progress"},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"updated": 2, "missing": []}

        for item_id in (first["id"], second["id"]):
            detail = client.get(f"/api/v1/ledger/items/{item_id}", headers=auth_headers).json()
            assert detail["status"] == "in_progress"
            assert detail["logs"][0]["kind"] == "field_change"
            assert detail["logs"][0]["meta"]["batch"] is True
            assert detail["logs"][0]["meta"]["changes"] == [
                {
                    "field": "status",
                    "label": "状态",
                    "from": "待处理",
                    "to": "处理中",
                    "truncated": False,
                }
            ]

    def test_batch_assign_and_clear(self, client, auth_headers, admin_user):
        """验证批量设置和清空负责人。"""
        first = create_item(client, auth_headers, title="A")
        second = create_item(client, auth_headers, title="B")
        ids = [first["id"], second["id"]]

        assigned = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": ids, "assignee_id": admin_user.id},
            headers=auth_headers,
        )
        assert assigned.status_code == 200
        assert assigned.json()["updated"] == 2

        cleared = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": ids, "clear_assignee": True},
            headers=auth_headers,
        )
        assert cleared.status_code == 200
        detail = client.get(f"/api/v1/ledger/items/{first['id']}", headers=auth_headers).json()
        assert detail["assignee"] is None
        clear_change = next(
            entry for entry in detail["logs"][0]["meta"]["changes"] if entry["field"] == "assignee_id"
        )
        assert clear_change["from"] == admin_user.display_name
        assert clear_change["to"] is None

    def test_batch_change_project(self, client, auth_headers):
        """验证批量调整记录所属项目。"""
        first = create_item(client, auth_headers, title="A")
        second = create_item(client, auth_headers, title="B")
        project = make_project(client, auth_headers)

        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [first["id"], second["id"]], "project_id": project["id"]},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"updated": 2, "missing": []}

        for item_id in (first["id"], second["id"]):
            detail = client.get(f"/api/v1/ledger/items/{item_id}", headers=auth_headers).json()
            assert detail["project_id"] == project["id"]
            assert detail["dept_id"] == project["dept_id"]
            assert "project_id" in detail["logs"][0]["meta"]["fields"]
            project_change = next(
                entry for entry in detail["logs"][0]["meta"]["changes"] if entry["field"] == "project_id"
            )
            assert project_change["from"] is None
            assert project_change["to"] == project["name"]

    def test_batch_rejects_unknown_project(self, client, auth_headers):
        """验证批量修改会拒绝不存在的项目。"""
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"]], "project_id": 9999},
            headers=auth_headers,
        )
        assert response.status_code == 400

    def test_batch_add_and_remove_tags(self, client, auth_headers):
        """验证批量增加和移除标签。"""
        item = create_item(client, auth_headers)
        tag = make_tag(client, auth_headers)

        added = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"]], "add_tag_ids": [tag["id"]]},
            headers=auth_headers,
        )
        assert added.status_code == 200
        detail = client.get(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).json()
        assert [entry["id"] for entry in detail["tags"]] == [tag["id"]]

        removed = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"]], "remove_tag_ids": [tag["id"]]},
            headers=auth_headers,
        )
        assert removed.status_code == 200
        detail = client.get(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).json()
        assert detail["tags"] == []
        tag_change = detail["logs"][0]["meta"]["changes"][0]
        assert tag_change["field"] == "tags"
        assert tag_change["from"] == tag["name"]
        assert tag_change["to"] is None

    def test_batch_reports_missing_ids(self, client, auth_headers):
        """验证批量操作会报告不存在的记录编号。"""
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"], 9999], "status": "done"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json() == {"updated": 1, "missing": [9999]}

    def test_batch_skips_noop_without_touching_activity(self, client, auth_headers):
        """验证无实际变化的批量修改不会刷新活动时间。"""
        item = create_item(client, auth_headers, status="in_progress")
        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"]], "status": "in_progress"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["updated"] == 0
        detail = client.get(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).json()
        assert len(detail["logs"]) == 1  # 只剩创建时那条

    def test_batch_rejects_empty_change_set(self, client, auth_headers):
        """验证批量修改必须至少包含一个变更字段。"""
        item = create_item(client, auth_headers)
        response = client.post("/api/v1/ledger/items/batch", json={"ids": [item["id"]]}, headers=auth_headers)
        assert response.status_code == 422

    def test_batch_rejects_conflicting_assignee(self, client, auth_headers, admin_user):
        """验证批量修改会拒绝互相冲突的负责人参数。"""
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"]], "assignee_id": admin_user.id, "clear_assignee": True},
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_batch_rejects_unknown_tag(self, client, auth_headers):
        """验证批量打标签会拒绝不存在的标签。"""
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/ledger/items/batch",
            json={"ids": [item["id"]], "add_tag_ids": [999]},
            headers=auth_headers,
        )
        assert response.status_code == 400


class TestBatchDelete:
    """批量软删除记录的接口行为。"""
    def test_batch_delete_moves_items_to_trash(self, client, auth_headers):
        """验证批量删除只把记录移入回收站。"""
        first = create_item(client, auth_headers, title="批量删除 A")
        second = create_item(client, auth_headers, title="批量删除 B")

        response = client.post(
            "/api/v1/ledger/items/batch-delete",
            json={"ids": [first["id"], second["id"]]},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"deleted": 2, "missing": []}

        ledger = client.get("/api/v1/ledger/items", headers=auth_headers).json()
        assert ledger["total"] == 0

        trash = client.get("/api/v1/ledger/items?deleted=true", headers=auth_headers).json()
        assert {item["id"] for item in trash["items"]} == {first["id"], second["id"]}

    def test_batch_delete_reports_missing_ids(self, client, auth_headers):
        """验证批量删除会报告不存在的记录编号。"""
        item = create_item(client, auth_headers, title="只删除这一条")

        response = client.post(
            "/api/v1/ledger/items/batch-delete",
            json={"ids": [item["id"], 9999]},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json() == {"deleted": 1, "missing": [9999]}


class TestPurge:
    """回收站彻底清理的接口行为。"""
    def test_purge_selected_only_removes_chosen_trash_items(self, client, auth_headers):
        """验证按编号清理时只删除选中的回收站记录。"""
        first = create_item(client, auth_headers, title="彻底删除 A")
        second = create_item(client, auth_headers, title="保留在回收站 B")
        third = create_item(client, auth_headers, title="保留在回收站 C")
        for item_id in (first["id"], second["id"], third["id"]):
            assert client.delete(f"/api/v1/ledger/items/{item_id}", headers=auth_headers).status_code == 204

        response = client.post(
            "/api/v1/ledger/items/purge",
            json={"ids": [first["id"]]},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"purged": 1, "missing": []}

        trash = client.get("/api/v1/ledger/items?deleted=true", headers=auth_headers).json()
        assert {item["id"] for item in trash["items"]} == {second["id"], third["id"]}

    def test_purge_all_only_clears_trash(self, client, auth_headers):
        """验证全部清理只会清空回收站。"""
        kept = create_item(client, auth_headers, title="仍在库中")
        first = create_item(client, auth_headers, title="回收站 A")
        second = create_item(client, auth_headers, title="回收站 B")
        for item_id in (first["id"], second["id"]):
            assert client.delete(f"/api/v1/ledger/items/{item_id}", headers=auth_headers).status_code == 204

        response = client.post(
            "/api/v1/ledger/items/purge",
            json={"ids": [], "purge_all": True},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"purged": 2, "missing": []}
        assert client.get("/api/v1/ledger/items?deleted=true", headers=auth_headers).json()["total"] == 0

        ledger = client.get("/api/v1/ledger/items", headers=auth_headers).json()
        assert [item["id"] for item in ledger["items"]] == [kept["id"]]

    def test_purge_requires_an_explicit_scope(self, client, auth_headers):
        """验证彻底清理必须显式指定范围。"""
        item = create_item(client, auth_headers, title="不能被空请求误删")
        assert client.delete(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).status_code == 204

        empty = client.post("/api/v1/ledger/items/purge", json={}, headers=auth_headers)
        assert empty.status_code == 422

        conflicting = client.post(
            "/api/v1/ledger/items/purge",
            json={"ids": [item["id"]], "purge_all": True},
            headers=auth_headers,
        )
        assert conflicting.status_code == 422
        assert client.get("/api/v1/ledger/items?deleted=true", headers=auth_headers).json()["total"] == 1

    def test_purge_treats_live_or_unknown_ids_as_missing(self, client, auth_headers):
        """验证正常记录和未知编号不会被彻底清理。"""
        live = create_item(client, auth_headers, title="在库记录不能硬删")

        response = client.post(
            "/api/v1/ledger/items/purge",
            json={"ids": [live["id"], 9999]},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"purged": 0, "missing": [live["id"], 9999]}
        assert client.get(f"/api/v1/ledger/items/{live['id']}", headers=auth_headers).status_code == 200

    def test_purge_removes_attachment_rows_and_files(
        self,
        client,
        auth_headers,
        db_session,
        tmp_path,
        monkeypatch,
    ):
        """验证彻底清理会同时删除附件记录和文件。"""
        from app.core.config import settings

        monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
        item = create_item(client, auth_headers, title="带附件的回收站记录")
        uploaded = client.post(
            f"/api/v1/ledger/items/{item['id']}/attachments",
            files={"file": ("evidence.txt", b"keep evidence", "text/plain")},
            headers=auth_headers,
        )
        assert uploaded.status_code == 201, uploaded.text

        attachment = db_session.execute(select(Attachment)).scalar_one()
        attachment_path = tmp_path / "uploads" / attachment.storage_key
        assert attachment_path.is_file()
        assert attachment.storage_key.startswith("ledger/attachments/")
        assert client.delete(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers).status_code == 204

        response = client.post(
            "/api/v1/ledger/items/purge",
            json={"ids": [item["id"]]},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert not attachment_path.exists()

        db_session.expire_all()
        assert db_session.get(Item, item["id"]) is None
        assert db_session.execute(select(func.count(Attachment.id))).scalar_one() == 0


class TestExport:
    """台账导出 Excel 的接口行为。"""
    def test_export_returns_xlsx_workbook(self, client, auth_headers, project):
        """验证导出返回可读取的 xlsx 工作簿。"""
        create_item(client, auth_headers, title="导出测试", project_id=project.id, due_date="2025-03-25")
        response = client.get("/api/v1/ledger/items/export", headers=auth_headers)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        assert "filename*=UTF-8''" in response.headers["content-disposition"]
        assert ".xlsx" in response.headers["content-disposition"]

        workbook = load_workbook(BytesIO(response.content))
        worksheet = workbook.active
        rows = list(worksheet.iter_rows(values_only=True))
        assert worksheet.title == "记录台账"
        assert rows[0][:3] == ("编号", "类型", "标题")
        assert rows[1][2] == "导出测试"
        assert rows[1][4] == project.name
        assert rows[1][9].date() == date(2025, 3, 25)
        assert worksheet.freeze_panes == "A2"
        assert worksheet.cell(row=1, column=1).border.left.style == "thin"
        assert worksheet.cell(row=2, column=1).border.bottom.style == "thin"
        workbook.close()

    def test_export_respects_filters(self, client, auth_headers):
        """验证导出遵守台账筛选条件。"""
        create_item(client, auth_headers, title="要导出的", type="issue")
        create_item(client, auth_headers, title="不该出现的", type="requirement")

        response = client.get("/api/v1/ledger/items/export?type=issue", headers=auth_headers)
        assert response.status_code == 200
        workbook = load_workbook(BytesIO(response.content))
        titles = [row[2] for row in workbook.active.iter_rows(min_row=2, values_only=True)]
        assert titles == ["要导出的"]
        workbook.close()

    def test_export_excludes_deleted(self, client, auth_headers):
        """验证导出不包含回收站记录。"""
        item = create_item(client, auth_headers, title="将被删除")
        client.delete(f"/api/v1/ledger/items/{item['id']}", headers=auth_headers)
        response = client.get("/api/v1/ledger/items/export", headers=auth_headers)
        workbook = load_workbook(BytesIO(response.content))
        titles = [row[2] for row in workbook.active.iter_rows(min_row=2, values_only=True)]
        assert "将被删除" not in titles
        workbook.close()

    def test_export_keeps_commas_in_cells(self, client, auth_headers):
        """验证单元格内的逗号不会被拆列。"""
        create_item(client, auth_headers, title="标题里有,逗号")
        response = client.get("/api/v1/ledger/items/export", headers=auth_headers)
        workbook = load_workbook(BytesIO(response.content))
        assert workbook.active.cell(row=2, column=3).value == "标题里有,逗号"
        workbook.close()

    def test_export_escapes_formula_like_text(self, client, auth_headers):
        """验证导出会转义公式样式的用户文本。"""
        create_item(client, auth_headers, title="=1+1", description="@SUM(A1:A2)")
        response = client.get("/api/v1/ledger/items/export", headers=auth_headers)
        workbook = load_workbook(BytesIO(response.content))
        assert workbook.active.cell(row=2, column=3).value == "'=1+1"
        assert workbook.active.cell(row=2, column=4).value == "'@SUM(A1:A2)"
        workbook.close()

    def test_export_reports_truncation(self, client, auth_headers, monkeypatch):
        """验证导出超过上限时会明确提示截断。"""
        create_item(client, auth_headers, title="只导出一条")

        from app.services.ledger import export as export_service

        monkeypatch.setattr(export_service, "count_items", lambda *args, **kwargs: 9)
        response = client.get("/api/v1/ledger/items/export", headers=auth_headers)

        assert response.status_code == 200
        assert response.headers["X-Total-Count"] == "9"
        assert response.headers["X-Truncated"] == "true"


class TestCreatedRangeFilter:
    """问答检索和导出都会用到提出时间范围，这里确认接口层能正确解析。"""

    def test_created_before_includes_whole_day(self, client, auth_headers):
        """验证提出时间上界包含整天。"""
        create_item(client, auth_headers, title="今天建的")
        today = date.today().isoformat()
        response = client.get(
            f"/api/v1/ledger/items?created_after={today}&created_before={today}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["total"] == 1

    def test_future_range_returns_nothing(self, client, auth_headers):
        """验证未来时间范围不会返回记录。"""
        create_item(client, auth_headers, title="今天建的")
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        response = client.get(
            f"/api/v1/ledger/items?created_after={tomorrow}",
            headers=auth_headers,
        )
        assert response.json()["total"] == 0

    def test_rejects_malformed_date(self, client, auth_headers):
        """验证格式错误的日期会被拒绝。"""
        response = client.get("/api/v1/ledger/items?created_after=not-a-date", headers=auth_headers)
        assert response.status_code == 422


class TestCompletedRangeFilter:
    """周报汇总要按"本周期完成了哪些"取数，靠完成时间范围筛。"""

    def test_completed_today_is_in_range(self, client, auth_headers):
        """验证今天完成的记录包含在完成时间范围内。"""
        item = create_item(client, auth_headers, title="今天完成的")
        assert client.post(
            f"/api/v1/ledger/items/{item['id']}/status", json={"to": "done"}, headers=auth_headers
        ).status_code == 200

        today = date.today().isoformat()
        response = client.get(
            f"/api/v1/ledger/items?completed_after={today}&completed_before={today}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert [entry["id"] for entry in response.json()["items"]] == [item["id"]]

    def test_open_items_never_match_completed_range(self, client, auth_headers):
        """验证未完成记录不会命中完成时间筛选。"""
        create_item(client, auth_headers, title="还没完成")
        today = date.today().isoformat()
        response = client.get(
            f"/api/v1/ledger/items?completed_after={today}&completed_before={today}",
            headers=auth_headers,
        )
        assert response.json()["total"] == 0


@pytest.mark.parametrize("method", ["export"])
def test_export_requires_auth(client, method):
    """验证导出接口要求登录。"""
    assert client.get(f"/api/v1/ledger/items/{method}").status_code == 401
