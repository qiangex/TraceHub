"""批量操作与 CSV 导出。"""

from datetime import date, timedelta

import pytest


def create_item(client, headers, **overrides):
    payload = {"title": "记录", "type": "requirement"}
    payload.update(overrides)
    response = client.post("/api/v1/items", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def make_tag(client, headers, name="性能", color="#2563eb"):
    response = client.post("/api/v1/tags", json={"name": name, "color": color}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


class TestBatchUpdate:
    def test_batch_change_status(self, client, auth_headers):
        first = create_item(client, auth_headers, title="A")
        second = create_item(client, auth_headers, title="B")

        response = client.post(
            "/api/v1/items/batch",
            json={"ids": [first["id"], second["id"]], "status": "in_progress"},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"updated": 2, "missing": []}

        for item_id in (first["id"], second["id"]):
            detail = client.get(f"/api/v1/items/{item_id}", headers=auth_headers).json()
            assert detail["status"] == "in_progress"
            assert detail["logs"][0]["kind"] == "field_change"
            assert detail["logs"][0]["meta"]["batch"] is True

    def test_batch_assign_and_clear(self, client, auth_headers, admin_user):
        first = create_item(client, auth_headers, title="A")
        second = create_item(client, auth_headers, title="B")
        ids = [first["id"], second["id"]]

        assigned = client.post(
            "/api/v1/items/batch",
            json={"ids": ids, "assignee_id": admin_user.id},
            headers=auth_headers,
        )
        assert assigned.status_code == 200
        assert assigned.json()["updated"] == 2

        cleared = client.post(
            "/api/v1/items/batch",
            json={"ids": ids, "clear_assignee": True},
            headers=auth_headers,
        )
        assert cleared.status_code == 200
        detail = client.get(f"/api/v1/items/{first['id']}", headers=auth_headers).json()
        assert detail["assignee"] is None

    def test_batch_add_and_remove_tags(self, client, auth_headers):
        item = create_item(client, auth_headers)
        tag = make_tag(client, auth_headers)

        added = client.post(
            "/api/v1/items/batch",
            json={"ids": [item["id"]], "add_tag_ids": [tag["id"]]},
            headers=auth_headers,
        )
        assert added.status_code == 200
        detail = client.get(f"/api/v1/items/{item['id']}", headers=auth_headers).json()
        assert [entry["id"] for entry in detail["tags"]] == [tag["id"]]

        removed = client.post(
            "/api/v1/items/batch",
            json={"ids": [item["id"]], "remove_tag_ids": [tag["id"]]},
            headers=auth_headers,
        )
        assert removed.status_code == 200
        detail = client.get(f"/api/v1/items/{item['id']}", headers=auth_headers).json()
        assert detail["tags"] == []

    def test_batch_reports_missing_ids(self, client, auth_headers):
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/items/batch",
            json={"ids": [item["id"], 9999], "status": "done"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json() == {"updated": 1, "missing": [9999]}

    def test_batch_skips_noop_without_touching_activity(self, client, auth_headers):
        item = create_item(client, auth_headers, status="in_progress")
        response = client.post(
            "/api/v1/items/batch",
            json={"ids": [item["id"]], "status": "in_progress"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["updated"] == 0
        detail = client.get(f"/api/v1/items/{item['id']}", headers=auth_headers).json()
        assert len(detail["logs"]) == 1  # 只剩创建时那条

    def test_batch_rejects_empty_change_set(self, client, auth_headers):
        item = create_item(client, auth_headers)
        response = client.post("/api/v1/items/batch", json={"ids": [item["id"]]}, headers=auth_headers)
        assert response.status_code == 422

    def test_batch_rejects_conflicting_assignee(self, client, auth_headers, admin_user):
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/items/batch",
            json={"ids": [item["id"]], "assignee_id": admin_user.id, "clear_assignee": True},
            headers=auth_headers,
        )
        assert response.status_code == 422

    def test_batch_rejects_unknown_tag(self, client, auth_headers):
        item = create_item(client, auth_headers)
        response = client.post(
            "/api/v1/items/batch",
            json={"ids": [item["id"]], "add_tag_ids": [999]},
            headers=auth_headers,
        )
        assert response.status_code == 400


class TestExport:
    def test_export_returns_csv_with_bom(self, client, auth_headers, project):
        create_item(client, auth_headers, title="导出测试", project_id=project.id)
        response = client.get("/api/v1/items/export", headers=auth_headers)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith("text/csv")
        assert "filename*=UTF-8''" in response.headers["content-disposition"]
        assert response.content.startswith(b"\xef\xbb\xbf")

        text = response.content.decode("utf-8-sig")
        lines = text.splitlines()
        assert lines[0].startswith("编号,类型,标题")
        assert "导出测试" in lines[1]
        assert project.name in lines[1]

    def test_export_respects_filters(self, client, auth_headers):
        create_item(client, auth_headers, title="要导出的", type="issue")
        create_item(client, auth_headers, title="不该出现的", type="requirement")

        response = client.get("/api/v1/items/export?type=issue", headers=auth_headers)
        assert response.status_code == 200
        text = response.content.decode("utf-8-sig")
        assert "要导出的" in text
        assert "不该出现的" not in text

    def test_export_excludes_deleted(self, client, auth_headers):
        item = create_item(client, auth_headers, title="将被删除")
        client.delete(f"/api/v1/items/{item['id']}", headers=auth_headers)
        response = client.get("/api/v1/items/export", headers=auth_headers)
        assert "将被删除" not in response.content.decode("utf-8-sig")

    def test_export_quotes_commas(self, client, auth_headers):
        create_item(client, auth_headers, title="标题里有,逗号")
        response = client.get("/api/v1/items/export", headers=auth_headers)
        text = response.content.decode("utf-8-sig")
        assert '"标题里有,逗号"' in text


class TestCreatedRangeFilter:
    """问答检索和导出都会用到提出时间范围，这里确认接口层能正确解析。"""

    def test_created_before_includes_whole_day(self, client, auth_headers):
        create_item(client, auth_headers, title="今天建的")
        today = date.today().isoformat()
        response = client.get(
            f"/api/v1/items?created_after={today}&created_before={today}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["total"] == 1

    def test_future_range_returns_nothing(self, client, auth_headers):
        create_item(client, auth_headers, title="今天建的")
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        response = client.get(
            f"/api/v1/items?created_after={tomorrow}",
            headers=auth_headers,
        )
        assert response.json()["total"] == 0

    def test_rejects_malformed_date(self, client, auth_headers):
        response = client.get("/api/v1/items?created_after=not-a-date", headers=auth_headers)
        assert response.status_code == 422


class TestCompletedRangeFilter:
    """周报汇总要按"本周期完成了哪些"取数，靠完成时间范围筛。"""

    def test_completed_today_is_in_range(self, client, auth_headers):
        item = create_item(client, auth_headers, title="今天完成的")
        assert client.post(
            f"/api/v1/items/{item['id']}/status", json={"to": "done"}, headers=auth_headers
        ).status_code == 200

        today = date.today().isoformat()
        response = client.get(
            f"/api/v1/items?completed_after={today}&completed_before={today}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert [entry["id"] for entry in response.json()["items"]] == [item["id"]]

    def test_open_items_never_match_completed_range(self, client, auth_headers):
        create_item(client, auth_headers, title="还没完成")
        today = date.today().isoformat()
        response = client.get(
            f"/api/v1/items?completed_after={today}&completed_before={today}",
            headers=auth_headers,
        )
        assert response.json()["total"] == 0


@pytest.mark.parametrize("method", ["export"])
def test_export_requires_auth(client, method):
    assert client.get(f"/api/v1/items/{method}").status_code == 401
