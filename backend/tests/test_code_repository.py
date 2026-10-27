"""SVN 手动拉取、提交记录与开发活动统计。"""

import time
from datetime import UTC, date, datetime

from sqlalchemy import select

from app.core.config import settings
from app.core.data_scope import DataScope
from app.core.svn_security import decrypt_svn_password
from app.models import CodeCommit, CodeRepository, Dept, Project
from app.schemas.code_repository import SvnPathData, SvnRevisionData
from app.services import code_repository_service, svn_service


def _create_repository(client, auth_headers, project) -> dict:
    response = client.post(
        "/api/v1/code/repositories",
        json={
            "name": "客户平台 SVN",
            "svn_url": "svn://svn.example.com/customer",
            "svn_username": "svn-service",
            "svn_password": "secret",
            "project_id": project.id,
            "include_paths": ["/trunk/src"],
            "exclude_paths": ["/trunk/src/generated"],
        },
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _wait_for_sync(client, auth_headers, repository_id: int) -> dict:
    for _ in range(100):
        response = client.get(
            f"/api/v1/code/repositories/{repository_id}/sync",
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        state = response.json()
        if state["status"] != "running":
            return state
        time.sleep(0.02)
    raise AssertionError("异步拉取任务未在测试超时时间内结束")


def _create_item(client, auth_headers, project) -> dict:
    response = client.post(
        "/api/v1/items",
        json={"title": "SVN 关联需求", "project_id": project.id},
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _revision(revision: int, message: str, paths: list[SvnPathData]) -> SvnRevisionData:
    return SvnRevisionData(
        revision=revision,
        author="zhangsan",
        committed_at=datetime.now(UTC),
        message=message,
        paths=paths,
        stats_complete=True,
    )


def test_manual_sync_imports_all_revisions_and_links_item(
    client, auth_headers, project, db_session, monkeypatch
):
    repository = _create_repository(client, auth_headers, project)
    item = _create_item(client, auth_headers, project)
    captured: dict = {"ranges": []}

    monkeypatch.setattr(settings, "svn_sync_batch_size", 2)
    monkeypatch.setattr(svn_service, "fetch_head_revision", lambda *args, **kwargs: 42)

    def fake_revisions(url, *, start_revision, end_revision, username, password):
        captured.update({"url": url, "username": username, "password": password})
        captured["ranges"].append((start_revision, end_revision))
        return [
            _revision(
                revision,
                (
                    f"feat: 完成导入校验 {item['code']}"
                    if revision == 42
                    else f"chore: revision {revision}"
                ),
                [
                    SvnPathData(
                        action="M",
                        path=f"/trunk/src/rev-{revision}.ts",
                        added_lines=1,
                        deleted_lines=0,
                    ),
                ],
            )
            for revision in range(start_revision, end_revision + 1)
        ]

    monkeypatch.setattr(svn_service, "fetch_revisions", fake_revisions)

    response = client.post(
        f"/api/v1/code/repositories/{repository['id']}/sync",
        headers=auth_headers,
    )
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "running"

    state = _wait_for_sync(client, auth_headers, repository["id"])
    assert state["status"] == "success"
    assert state["target_revision"] == 42
    assert state["total_revisions"] == 42
    assert state["processed_revisions"] == 42
    assert state["imported"] == 42
    assert state["duplicates"] == 0
    assert state["linked_items"] == 1
    assert state["last_synced_revision"] == 42
    assert captured["url"] == "svn://svn.example.com/customer"
    assert captured["username"] == "svn-service"
    assert captured["password"] == "secret"
    assert captured["ranges"][0] == (1, 2)
    assert captured["ranges"][-1] == (41, 42)
    assert len(captured["ranges"]) == 21

    db_session.expire_all()
    stored = db_session.get(CodeRepository, repository["id"])
    assert stored is not None
    assert stored.svn_password_encrypted != "secret"
    assert decrypt_svn_password(stored.svn_password_encrypted) == "secret"

    commits = client.get("/api/v1/code/commits", headers=auth_headers).json()
    assert commits["total"] == 42
    latest = commits["items"][0]
    assert latest["revision"] == 42
    assert latest["changed_files"] == 1
    assert latest["added_lines"] == 1
    assert latest["deleted_lines"] == 0
    assert latest["items"][0]["id"] == item["id"]

    diff_call: dict = {}

    def fake_diff(url, revision, *, username, password):
        diff_call.update(
            {
                "url": url,
                "revision": revision,
                "username": username,
                "password": password,
            }
        )
        return (
            "Index: trunk/src/rev-42.ts\n"
            "===================================================================\n"
            "--- trunk/src/rev-42.ts\t(revision 41)\n"
            "+++ trunk/src/rev-42.ts\t(revision 42)\n"
            "@@ -0,0 +1 @@\n"
            "+new line\n",
            False,
        )

    monkeypatch.setattr(svn_service, "fetch_revision_diff", fake_diff)
    detail_response = client.get(
        f"/api/v1/code/commits/{latest['id']}",
        headers=auth_headers,
    )
    assert detail_response.status_code == 200, detail_response.text
    detail = detail_response.json()
    assert detail["revision"] == 42
    assert detail["changed_paths"][0]["path"] == "/trunk/src/rev-42.ts"
    assert detail["diff"].startswith("Index: trunk/src/rev-42.ts")
    assert detail["diff_truncated"] is False
    assert detail["diff_error"] is None
    assert diff_call == {
        "url": "svn://svn.example.com/customer",
        "revision": 42,
        "username": "svn-service",
        "password": "secret",
    }

    missing_response = client.get("/api/v1/code/commits/999999", headers=auth_headers)
    assert missing_response.status_code == 404

    logs = client.get(f"/api/v1/items/{item['id']}/logs", headers=auth_headers).json()
    assert len([log for log in logs if "SVN 提交 r42" in log["body"]]) == 1

    monkeypatch.setattr(
        svn_service,
        "fetch_revisions",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("已是最新时不应读取提交")),
    )
    latest_response = client.post(
        f"/api/v1/code/repositories/{repository['id']}/sync",
        headers=auth_headers,
    )
    assert latest_response.status_code == 202, latest_response.text
    latest_state = _wait_for_sync(client, auth_headers, repository["id"])
    assert latest_state["status"] == "success"
    assert latest_state["imported"] == 0
    assert latest_state["total_revisions"] == 0

    url_change = client.patch(
        f"/api/v1/code/repositories/{repository['id']}",
        json={"svn_url": "svn://svn.example.com/another"},
        headers=auth_headers,
    )
    assert url_change.status_code == 400
    assert url_change.json()["detail"] == "仓库已有提交记录，不能修改 SVN 地址；请新建仓库后重新拉取"


def test_manual_sync_records_readable_error_and_clears_it(client, auth_headers, project, monkeypatch):
    repository = _create_repository(client, auth_headers, project)

    def fail_head(*args, **kwargs):
        raise svn_service.SvnSyncError("SVN 认证失败，请检查仓库账号和密码")

    monkeypatch.setattr(svn_service, "fetch_head_revision", fail_head)
    response = client.post(
        f"/api/v1/code/repositories/{repository['id']}/sync",
        headers=auth_headers,
    )
    assert response.status_code == 202
    failed = _wait_for_sync(client, auth_headers, repository["id"])
    assert failed["status"] == "failed"
    assert failed["error"] == "SVN 认证失败，请检查仓库账号和密码"
    repositories = client.get("/api/v1/code/repositories", headers=auth_headers).json()
    assert repositories[0]["last_error"] == "SVN 认证失败，请检查仓库账号和密码"

    monkeypatch.setattr(svn_service, "fetch_head_revision", lambda *args, **kwargs: 1)
    monkeypatch.setattr(
        svn_service,
        "fetch_revisions",
        lambda *args, **kwargs: [
            _revision(
                1,
                "fix: 恢复拉取",
                [SvnPathData(action="M", path="/trunk/src/import.ts", added_lines=1, deleted_lines=1)],
            )
        ],
    )
    recovered = client.post(
        f"/api/v1/code/repositories/{repository['id']}/sync",
        headers=auth_headers,
    )
    assert recovered.status_code == 202, recovered.text
    recovered_state = _wait_for_sync(client, auth_headers, repository["id"])
    assert recovered_state["status"] == "success"
    repositories = client.get("/api/v1/code/repositories", headers=auth_headers).json()
    assert repositories[0]["last_error"] is None
    assert repositories[0]["last_synced_revision"] == 1


def test_manual_sync_requires_svn_url(client, auth_headers, project):
    response = client.post(
        "/api/v1/code/repositories",
        json={"name": "无地址仓库", "project_id": project.id},
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    repository = response.json()

    sync = client.post(
        f"/api/v1/code/repositories/{repository['id']}/sync",
        headers=auth_headers,
    )
    assert sync.status_code == 400
    assert sync.json()["detail"] == "仓库未配置 SVN 地址"


def test_repository_rejects_non_svn_url(client, auth_headers, project):
    response = client.post(
        "/api/v1/code/repositories",
        json={"name": "错误地址仓库", "svn_url": "ftp://example.com/repo", "project_id": project.id},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_include_path_prefix_does_not_match_sibling_directory(
    client, auth_headers, project, monkeypatch
):
    """`/trunk/src` 不能命中 `/trunk/src2`、`/trunk/src20` 这种同前缀的邻目录。"""
    repository = _create_repository(client, auth_headers, project)
    monkeypatch.setattr(svn_service, "fetch_head_revision", lambda *args, **kwargs: 1)
    monkeypatch.setattr(
        svn_service,
        "fetch_revisions",
        lambda *args, **kwargs: [
            _revision(
                1,
                "chore: 邻目录改动",
                [
                    SvnPathData(action="M", path="/trunk/src2/import.ts", added_lines=9, deleted_lines=0),
                    SvnPathData(action="M", path="/trunk/src20/import.ts", added_lines=9, deleted_lines=0),
                    SvnPathData(action="M", path="/trunk/src/import.ts", added_lines=9, deleted_lines=0),
                ],
            )
        ],
    )
    response = client.post(
        f"/api/v1/code/repositories/{repository['id']}/sync",
        headers=auth_headers,
    )
    assert response.status_code == 202, response.text
    state = _wait_for_sync(client, auth_headers, repository["id"])
    assert state["status"] == "success"
    commit = client.get("/api/v1/code/commits", headers=auth_headers).json()["items"][0]
    assert commit["changed_files"] == 1


def test_repository_password_can_be_updated_and_cleared(client, auth_headers, project, db_session):
    response = client.post(
        "/api/v1/code/repositories",
        json={
            "name": "密码测试仓库",
            "svn_url": "svn://svn.example.com/password",
            "svn_username": "svn-service",
            "project_id": project.id,
        },
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    repository_id = response.json()["id"]
    assert response.json()["has_svn_password"] is False

    updated = client.patch(
        f"/api/v1/code/repositories/{repository_id}",
        json={"svn_password": "new-secret"},
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["has_svn_password"] is True
    db_session.expire_all()
    stored = db_session.get(CodeRepository, repository_id)
    assert stored is not None
    assert decrypt_svn_password(stored.svn_password_encrypted) == "new-secret"

    cleared = client.patch(
        f"/api/v1/code/repositories/{repository_id}",
        json={"clear_svn_password": True},
        headers=auth_headers,
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["has_svn_password"] is False


def test_ingest_revision_is_idempotent(db_session, admin_user, project):
    repository = CodeRepository(
        name="幂等测试仓库",
        project_id=project.id,
    )
    db_session.add(repository)
    db_session.commit()
    db_session.refresh(repository)
    revision = _revision(
        7,
        "chore: 重复拉取",
        [SvnPathData(action="M", path="/trunk/src/import.ts", added_lines=1, deleted_lines=1)],
    )

    _, _, first_duplicate = code_repository_service.ingest_revision(
        db_session, repository, revision, admin_user
    )
    _, _, second_duplicate = code_repository_service.ingest_revision(
        db_session, repository, revision, admin_user
    )

    assert first_duplicate is False
    assert second_duplicate is True
    assert len(db_session.scalars(select(CodeCommit)).all()) == 1
    assert repository.last_synced_revision == 7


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

    repo_a = CodeRepository(name="仓库 A", project_id=project_a.id)
    repo_b = CodeRepository(name="仓库 B", project_id=project_b.id)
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
    assert [repo.name for repo in repos] == ["仓库 A"]
    assert repos[0].project_name == "项目 A"

    unrestricted = DataScope(unrestricted=True)
    project_rows, project_total = code_repository_service.list_commits(
        db_session, data_scope=unrestricted, project_id=project_a.id
    )
    assert project_total == 1
    assert [row.message for row in project_rows] == ["A"]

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
