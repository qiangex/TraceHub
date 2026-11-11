"""检索与统计。"""

from datetime import date, timedelta


def test_search_matches_description(client, auth_headers, project):
    client.post(
        "/api/v1/items",
        json={"title": "登录异常", "description": "Safari 浏览器白屏", "project_id": project.id},
        headers=auth_headers,
    )
    client.post("/api/v1/items", json={"title": "导出报表"}, headers=auth_headers)

    result = client.get("/api/v1/search?q=Safari", headers=auth_headers).json()
    assert result["total"] == 1
    assert "Safari" in result["items"][0]["snippet"]

    assert client.get("/api/v1/search?q=不存在的关键词", headers=auth_headers).json()["total"] == 0


def test_filter_by_project_and_type(client, auth_headers, project):
    client.post(
        "/api/v1/items", json={"title": "需求 A", "type": "requirement", "project_id": project.id}, headers=auth_headers
    )
    client.post(
        "/api/v1/items", json={"title": "问题 B", "type": "issue", "project_id": project.id}, headers=auth_headers
    )
    client.post("/api/v1/items", json={"title": "需求 C", "type": "requirement"}, headers=auth_headers)

    filtered = client.get(f"/api/v1/items?project_id={project.id}&type=requirement", headers=auth_headers).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["title"] == "需求 A"


def test_filter_unassigned_project(client, auth_headers, project):
    client.post("/api/v1/items", json={"title": "有项目", "project_id": project.id}, headers=auth_headers)
    client.post("/api/v1/items", json={"title": "未归类"}, headers=auth_headers)

    filtered = client.get("/api/v1/items?project_id=0", headers=auth_headers).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["title"] == "未归类"


def test_overdue_filter(client, auth_headers):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    client.post("/api/v1/items", json={"title": "已超期", "due_date": yesterday}, headers=auth_headers)
    client.post("/api/v1/items", json={"title": "未到期", "due_date": tomorrow}, headers=auth_headers)

    overdue = client.get("/api/v1/items?overdue_only=true", headers=auth_headers).json()
    assert overdue["total"] == 1
    assert overdue["items"][0]["title"] == "已超期"

    untouched = client.get("/api/v1/items", headers=auth_headers).json()
    assert untouched["total"] == 2


def test_overview_counts(client, auth_headers):
    client.post("/api/v1/items", json={"title": "A", "type": "issue", "priority": "high"}, headers=auth_headers)
    item = client.post("/api/v1/items", json={"title": "B", "type": "requirement"}, headers=auth_headers).json()
    client.post(f"/api/v1/items/{item['id']}/status", json={"to": "done"}, headers=auth_headers)

    overview = client.get("/api/v1/stats/overview", headers=auth_headers).json()
    assert overview["total"] == 2
    assert overview["open_total"] == 1

    by_status = {bucket["key"]: bucket["count"] for bucket in overview["by_status"]}
    assert by_status["pending"] == 1
    assert by_status["done"] == 1

    types = {bucket["key"]: bucket["count"] for bucket in overview["by_type"]}
    assert types["issue"] == 1


def test_project_summary(client, auth_headers, project):
    client.post("/api/v1/items", json={"title": "A", "project_id": project.id}, headers=auth_headers)
    client.post("/api/v1/items", json={"title": "B", "project_id": project.id}, headers=auth_headers)
    client.post("/api/v1/items", json={"title": "未归类"}, headers=auth_headers)

    summaries = client.get("/api/v1/projects/summary", headers=auth_headers).json()
    by_name = {row["name"]: row for row in summaries}
    assert by_name["测试项目"]["total"] == 2
    assert by_name["未归类"]["total"] == 1


def test_trend_has_one_point_per_day(client, auth_headers):
    client.post("/api/v1/items", json={"title": "A"}, headers=auth_headers)
    trend = client.get("/api/v1/stats/trend?days=7", headers=auth_headers).json()
    assert len(trend) == 7
    assert sum(point["created"] for point in trend) == 1
