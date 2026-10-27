"""SVN 代码仓库接入与开发活动统计。"""

from datetime import UTC, date, datetime

from app.core.config import settings
from app.core.data_scope import DataScope
from app.models import CodeCommit, CodeRepository, Dept, Project
from app.services import code_repository_service

TOKEN_HEADER = {"X-TraceHub-Token": settings.ingest_token}


def _create_repository(client, auth_headers, project) -> dict:
    response = client.post(
        "/api/v1/code/repositories",
        json={
            "name": "客户平台 SVN",
            "repository_key": "customer-platform",
            "svn_url": "svn://svn.example.com/customer",
            "svn_username": "svn-service",
            "project_id": project.id,
            "include_paths": ["/trunk/src"],
            "exclude_paths": ["/trunk/src/generated"],
        },
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_item(client, auth_headers, project) -> dict:
    response = client.post(
        "/api/v1/items",
        json={"title": "SVN 关联需求", "project_id": project.id},
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_svn_revision_is_idempotent_and_links_item(client, auth_headers, project):
    repository = _create_repository(client, auth_headers, project)
    assert repository["svn_username"] == "svn-service"
    item = _create_item(client, auth_headers, project)
    payload = {
        "repository_key": repository["repository_key"],
        "revision": 42,
        "author": "zhangsan",
        "committed_at": datetime.now(UTC).isoformat(),
        "message": f"feat: 完成导入校验 {item['code']}",
        "paths": [
            {"action": "M", "path": "/trunk/src/import.ts", "added_lines": 8, "deleted_lines": 2},
            {"action": "A", "path": "/trunk/src/generated/api.ts", "added_lines": 100},
            {"action": "M", "path": "/trunk/docs/readme.md", "added_lines": 3},
        ],
    }

    first = client.post("/api/v1/integrations/svn/revisions", json=payload, headers=TOKEN_HEADER)
    assert first.status_code == 200, first.text
    assert first.json()["linked"] == [item["code"]]
    assert first.json()["duplicate"] is False
    second = client.post("/api/v1/integrations/svn/revisions", json=payload, headers=TOKEN_HEADER)
    assert second.status_code == 200, second.text
    assert second.json()["duplicate"] is True

    commits = client.get("/api/v1/code/commits", headers=auth_headers).json()
    assert commits["total"] == 1
    commit = commits["items"][0]
    assert commit["changed_files"] == 1
    assert commit["added_lines"] == 8
    assert commit["deleted_lines"] == 2
    assert commit["items"][0]["id"] == item["id"]

    logs = client.get(f"/api/v1/items/{item['id']}/logs", headers=auth_headers).json()
    assert len([log for log in logs if "SVN 提交 r42" in log["body"]]) == 1


def test_repository_svn_account_and_weekly_report(client, auth_headers, project):
    repository = _create_repository(client, auth_headers, project)
    payload = {
        "repository_key": repository["repository_key"],
        "revision": 43,
        "author": "lisi",
        "committed_at": datetime.now(UTC).isoformat(),
        "message": "fix: 修复客户导入",
        "paths": [{"action": "M", "path": "/trunk/src/import.ts", "added_lines": 5, "deleted_lines": 1}],
    }
    assert (
        client.post("/api/v1/integrations/svn/revisions", json=payload, headers=TOKEN_HEADER).status_code
        == 200
    )

    commits = client.get("/api/v1/code/commits", headers=auth_headers).json()["items"]
    assert commits[0]["author_name"] == "lisi"

    report = client.get("/api/v1/ai/weekly-report?days=7", headers=auth_headers)
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["development"]["revisions"] == 1
    assert body["development"]["worklog_days"] == 0
    assert "SVN" in body["sources"]
    assert body["sections"]["代码活动"]


def test_repository_filters_paths_and_requires_token(client, auth_headers, project):
    repository = _create_repository(client, auth_headers, project)
    payload = {
        "repository_key": repository["repository_key"],
        "revision": 44,
        "author": "wangwu",
        "committed_at": datetime.now(UTC).isoformat(),
        "message": "chore: 生成文件",
        "paths": [{"action": "M", "path": "/trunk/src/generated/api.ts", "added_lines": 50}],
    }
    assert client.post("/api/v1/integrations/svn/revisions", json=payload).status_code == 401

    response = client.post("/api/v1/integrations/svn/revisions", json=payload, headers=TOKEN_HEADER)
    assert response.status_code == 200, response.text
    commit = client.get("/api/v1/code/commits", headers=auth_headers).json()["items"][0]
    assert commit["changed_files"] == 0


def test_include_path_prefix_does_not_match_sibling_directory(client, auth_headers, project):
    """`/trunk/src` 不能命中 `/trunk/src2`、`/trunk/src20` 这种同前缀的邻目录。"""
    repository = _create_repository(client, auth_headers, project)
    payload = {
        "repository_key": repository["repository_key"],
        "revision": 45,
        "author": "wangwu",
        "committed_at": datetime.now(UTC).isoformat(),
        "message": "chore: 邻目录改动",
        "paths": [
            {"action": "M", "path": "/trunk/src2/import.ts", "added_lines": 9},
            {"action": "M", "path": "/trunk/src20/import.ts", "added_lines": 9},
            {"action": "M", "path": "/trunk/src/import.ts", "added_lines": 9},
        ],
    }
    response = client.post("/api/v1/integrations/svn/revisions", json=payload, headers=TOKEN_HEADER)
    assert response.status_code == 200, response.text
    commit = client.get("/api/v1/code/commits", headers=auth_headers).json()["items"][0]
    assert commit["changed_files"] == 1


def test_sync_failure_records_last_error_then_success_clears_it(client, auth_headers, project):
    repository = _create_repository(client, auth_headers, project)

    assert (
        client.post(
            "/api/v1/integrations/svn/sync-failures",
            json={"repository_key": repository["repository_key"], "message": "svnlook 读不到 diff"},
        ).status_code
        == 401
    )

    failure = client.post(
        "/api/v1/integrations/svn/sync-failures",
        json={"repository_key": repository["repository_key"], "message": "svnlook 读不到 diff"},
        headers=TOKEN_HEADER,
    )
    assert failure.status_code == 200, failure.text
    assert failure.json() == {"recorded": True, "repository_key": "customer-platform"}
    assert client.get("/api/v1/code/repositories", headers=auth_headers).json()[0]["last_error"] == (
        "svnlook 读不到 diff"
    )

    unknown = client.post(
        "/api/v1/integrations/svn/sync-failures",
        json={"repository_key": "no-such-repo", "message": "x"},
        headers=TOKEN_HEADER,
    )
    assert unknown.status_code == 200, unknown.text
    assert unknown.json()["recorded"] is False

    payload = {
        "repository_key": repository["repository_key"],
        "revision": 46,
        "author": "zhangsan",
        "committed_at": datetime.now(UTC).isoformat(),
        "message": "fix: 恢复上报",
        "paths": [{"action": "M", "path": "/trunk/src/import.ts", "added_lines": 1, "deleted_lines": 1}],
    }
    assert (
        client.post("/api/v1/integrations/svn/revisions", json=payload, headers=TOKEN_HEADER).status_code
        == 200
    )
    assert client.get("/api/v1/code/repositories", headers=auth_headers).json()[0]["last_error"] is None


def test_commit_scope_follows_repository_project_department(db_session):
    """提交记录的数据范围跟随所属仓库项目的部门，不属于可见范围的仓库读不到。"""
    dept_a = Dept(dept_name="A 部", ancestors="0", order_num=0, status="0")
    dept_b = Dept(dept_name="B 部", ancestors="0", order_num=0, status="0")
    db_session.add_all([dept_a, dept_b])
    db_session.flush()

    project_a = Project(name="项目 A", dept_id=dept_a.id)
    project_b = Project(name="项目 B", dept_id=dept_b.id)
    db_session.add_all([project_a, project_b])
    db_session.flush()

    repo_a = CodeRepository(name="仓库 A", repository_key="repo-a", project_id=project_a.id)
    repo_b = CodeRepository(name="仓库 B", repository_key="repo-b", project_id=project_b.id)
    db_session.add_all([repo_a, repo_b])
    db_session.flush()

    now = datetime.now(UTC).replace(tzinfo=None)
    db_session.add_all(
        [
            CodeCommit(repository_id=repo_a.id, revision=1, author_name="a", committed_at=now, message="A"),
            CodeCommit(repository_id=repo_b.id, revision=1, author_name="b", committed_at=now, message="B"),
        ]
    )
    db_session.commit()

    scope = DataScope(dept_ids=frozenset({dept_a.id}))
    rows, total = code_repository_service.list_commits(db_session, data_scope=scope)
    assert total == 1
    assert [row.message for row in rows] == ["A"]

    stats = code_repository_service.development_stats(
        db_session,
        start=date(2000, 1, 1),
        end=date(2100, 1, 1),
        data_scope=scope,
    )
    assert stats["revisions"] == 1

    repos = code_repository_service.list_repositories(db_session, data_scope=scope)
    assert [repo.repository_key for repo in repos] == ["repo-a"]
    assert repos[0].project_name == "项目 A"

    # 项目过滤用子查询实现，不能和 `CodeCommit.repository` 的 joined eager load 冲突
    unrestricted = DataScope(unrestricted=True)
    project_rows, project_total = code_repository_service.list_commits(
        db_session, data_scope=unrestricted, project_id=project_a.id
    )
    assert project_total == 1
    assert [row.message for row in project_rows] == ["A"]

    # 范围与项目条件叠加：B 项目在 A 部范围外，应为空
    hidden_rows, hidden_total = code_repository_service.list_commits(
        db_session, data_scope=scope, project_id=project_b.id
    )
    assert hidden_total == 0
    assert hidden_rows == []

    project_stats = code_repository_service.development_stats(
        db_session,
        start=date(2000, 1, 1),
        end=date(2100, 1, 1),
        project_id=project_a.id,
        data_scope=unrestricted,
    )
    assert project_stats["revisions"] == 1
