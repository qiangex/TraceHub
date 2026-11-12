"""台账筛选与项目汇总。"""

from datetime import date, timedelta


def test_filter_by_project_and_type(client, auth_headers, project):
    """验证台账可以同时按项目和类型筛选。"""
    client.post(
        "/api/v1/ledger/items",
        json={"title": "需求 A", "type": "requirement", "project_id": project.id},
        headers=auth_headers,
    )
    client.post(
        "/api/v1/ledger/items",
        json={"title": "问题 B", "type": "issue", "project_id": project.id},
        headers=auth_headers,
    )
    client.post("/api/v1/ledger/items", json={"title": "需求 C", "type": "requirement"}, headers=auth_headers)

    filtered = client.get(f"/api/v1/ledger/items?project_id={project.id}&type=requirement", headers=auth_headers).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["title"] == "需求 A"


def test_filter_unassigned_project(client, auth_headers, project):
    """验证可以筛选未归属项目的记录。"""
    client.post("/api/v1/ledger/items", json={"title": "有项目", "project_id": project.id}, headers=auth_headers)
    client.post("/api/v1/ledger/items", json={"title": "未归类"}, headers=auth_headers)

    filtered = client.get("/api/v1/ledger/items?project_id=0", headers=auth_headers).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["title"] == "未归类"


def test_overdue_filter(client, auth_headers):
    """验证逾期筛选只返回未完成且已过期的记录。"""
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    client.post("/api/v1/ledger/items", json={"title": "已超期", "due_date": yesterday}, headers=auth_headers)
    client.post("/api/v1/ledger/items", json={"title": "未到期", "due_date": tomorrow}, headers=auth_headers)

    overdue = client.get("/api/v1/ledger/items?overdue_only=true", headers=auth_headers).json()
    assert overdue["total"] == 1
    assert overdue["items"][0]["title"] == "已超期"

    untouched = client.get("/api/v1/ledger/items", headers=auth_headers).json()
    assert untouched["total"] == 2


def test_project_summary(client, auth_headers, project):
    """验证项目汇总返回各状态记录数量。"""
    client.post("/api/v1/ledger/items", json={"title": "A", "project_id": project.id}, headers=auth_headers)
    client.post("/api/v1/ledger/items", json={"title": "B", "project_id": project.id}, headers=auth_headers)
    client.post("/api/v1/ledger/items", json={"title": "未归类"}, headers=auth_headers)

    summaries = client.get("/api/v1/ledger/projects/summary", headers=auth_headers).json()
    by_name = {row["name"]: row for row in summaries}
    assert by_name["测试项目"]["total"] == 2
    assert by_name["未归类"]["total"] == 1
