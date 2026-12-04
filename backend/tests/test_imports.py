"""资料库导入任务：批量创建、草稿持久化、失败隔离和版本固定。"""

import io
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import library_policy
from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.db.base import utcnow
from app.models import Item, LibraryDocument, LibraryImportItem, LibraryImportTask, LibraryJob, User, Worklog
from app.schemas.library import LibraryImportTaskCommitRequest
from app.services.library import document_import as document_import_service
from app.services.library import embeddings as library_embeddings
from app.services.library import import_task as import_task_service
from app.services.library import jobs as library_jobs

IMPORTS_API = "/api/v1/library/import-tasks"
UPLOADS_API = "/api/v1/library/uploads"
DOCUMENTS_API = "/api/v1/library/documents"


@pytest.fixture(autouse=True)
def _import_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """构造测试用导入存储目录。"""
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "library_inline_processing", True)
    monkeypatch.setattr(library_embeddings, "is_available", lambda: False)
    monkeypatch.setattr(library_embeddings, "embed_query", lambda _text: None)


def _upload_document(
    client,
    headers: dict[str, str],
    content: str,
    filename: str,
    *,
    project_id: int | None = None,
) -> tuple[int, int]:
    """上传一份可解析的测试文档。"""
    response = client.post(
        UPLOADS_API,
        files={"file": (filename, io.BytesIO(content.encode()), "text/markdown")},
        data={
            **({"project_id": str(project_id)} if project_id is not None else {}),
            "category": "requirement",
        },
        headers=headers,
    )
    assert response.status_code == 202, response.text
    draft_id = response.json()["draft"]["id"]
    drafts = client.get(UPLOADS_API, headers=headers)
    assert drafts.status_code == 200, drafts.text
    draft = next((item for item in drafts.json() if item["id"] == draft_id), None)
    assert draft is not None, f"上传暂存 {draft_id} 不存在"
    assert draft["status"] == "resolved", draft["error"]
    document_id = draft["resolved_document_id"]
    document = client.get(f"{DOCUMENTS_API}/{document_id}", headers=headers)
    assert document.status_code == 200, document.text
    return document_id, document.json()["current_version"]["id"]


def _create_tasks(client, headers: dict[str, str], version_ids: list[int], **payload):
    """按给定文档批量创建导入任务。"""
    response = client.post(
        IMPORTS_API,
        json={"version_ids": version_ids, "mode": "rule", **payload},
        headers=headers,
    )
    assert response.status_code == 202, response.text
    return response.json()


def test_batch_tasks_persist_drafts_and_keep_one_batch(
    client,
    auth_headers,
    project,
):
    """验证批量任务会持久化草稿并共用同一批次。"""
    first_document_id, first_version_id = _upload_document(
        client,
        auth_headers,
        "# 需求\n\n## 2026-10-30 周四\n\n- [ ] 登录页错误提示需要可读（2天）\n",
        "登录提示.md",
        project_id=project.id,
    )
    second_document_id, second_version_id = _upload_document(
        client,
        auth_headers,
        "# 需求\n\n## 2026-10-30 周四\n\n- [ ] 导出任务支持失败重试（1天）\n",
        "导出重试.md",
        project_id=project.id,
    )

    created = _create_tasks(
        client,
        auth_headers,
        [first_version_id, second_version_id],
        project_id=project.id,
        create_worklogs=False,
    )

    assert len(created["tasks"]) == 2
    assert {task["batch_id"] for task in created["tasks"]} == {created["batch_id"]}
    assert {task["document_id"] for task in created["tasks"]} == {
        first_document_id,
        second_document_id,
    }

    listed = client.get(
        IMPORTS_API,
        params={"batch_id": created["batch_id"], "view": "all"},
        headers=auth_headers,
    )
    assert listed.status_code == 200, listed.text
    tasks = listed.json()["items"]
    assert {task["status"] for task in tasks} == {"awaiting_confirmation"}
    assert all(task["entry_count"] >= 1 for task in tasks)

    detail = client.get(f"{IMPORTS_API}/{tasks[0]['id']}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["draft"]["filename"].endswith(".md")
    assert body["draft"]["entry_count"] >= 1
    assert body["draft"]["entries"][0]["title"]
    assert body["project_id"] == project.id

    stats = client.get(f"{IMPORTS_API}/stats", headers=auth_headers)
    assert stats.status_code == 200, stats.text
    assert stats.json()["awaiting"] == 2
    assert stats.json()["running"] == 0


def test_commit_task_creates_records_and_fixes_source_version(
    client,
    auth_headers,
    project,
):
    """验证确认任务会创建记录并回填来源资料版本。"""
    document_id, version_id = _upload_document(
        client,
        auth_headers,
        "# 问题记录\n\n## 2026-10-30 周四\n\n- [ ] 登录失败时展示可读提示（2天）【提出人：测试】\n",
        "问题记录.md",
        project_id=project.id,
    )
    listed = client.get(
        DOCUMENTS_API,
        params={"keyword": "问题记录", "pageSize": 200},
        headers=auth_headers,
    )
    assert listed.status_code == 200, listed.text
    assert next(item for item in listed.json()["items"] if item["id"] == document_id)["import_status"] == "ready"

    created = _create_tasks(
        client,
        auth_headers,
        [version_id],
        project_id=project.id,
        create_worklogs=False,
    )
    task_id = created["tasks"][0]["id"]
    listed = client.get(
        DOCUMENTS_API,
        params={"keyword": "问题记录", "pageSize": 200},
        headers=auth_headers,
    )
    assert next(item for item in listed.json()["items"] if item["id"] == document_id)["import_status"] == "importing"
    detail = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers).json()
    draft_entry = detail["draft"]["entries"][0]

    committed = client.post(
        f"{IMPORTS_API}/{task_id}/commit",
        json={
            "project_id": project.id,
            "create_worklogs": False,
            "entries": [
                {
                    "title": draft_entry["title"],
                    "type": "issue",
                    "description": draft_entry["description"],
                    "raw_text": draft_entry["raw_text"],
                    "status": "pending",
                    "priority": "high",
                }
            ],
        },
        headers=auth_headers,
    )
    assert committed.status_code == 200, committed.text
    result = committed.json()
    assert result["created"] == 1
    item_id = result["items"][0]["id"]

    links = client.get(f"/api/v1/library/items/{item_id}/links", headers=auth_headers)
    assert links.status_code == 200, links.text
    assert links.json()[0]["version_id"] == version_id
    assert links.json()[0]["document_id"] == document_id
    assert links.json()[0]["relation_type"] == "source"

    completed = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers)
    assert completed.status_code == 200, completed.text
    task = completed.json()
    assert task["status"] == "completed"
    assert task["created_count"] == 1
    assert task["items"][0]["item_id"] == item_id
    assert task["items"][0]["item_code"] == result["items"][0]["code"]

    listed = client.get(
        DOCUMENTS_API,
        params={"keyword": "问题记录", "pageSize": 200},
        headers=auth_headers,
    )
    assert next(item for item in listed.json()["items"] if item["id"] == document_id)["import_status"] == "imported"


def test_import_task_list_sorts_by_title_and_created_time(
    client,
    auth_headers,
    project,
):
    """验证任务列表支持按标题和创建时间排序。"""
    _, alpha_version_id = _upload_document(
        client,
        auth_headers,
        "# Alpha\n\n## 2026-10-30 周四\n\n- [ ] Alpha 任务（1天）\n",
        "Alpha.md",
        project_id=project.id,
    )
    _, zulu_version_id = _upload_document(
        client,
        auth_headers,
        "# Zulu\n\n## 2026-10-30 周四\n\n- [ ] Zulu 任务（1天）\n",
        "Zulu.md",
        project_id=project.id,
    )
    created = _create_tasks(
        client,
        auth_headers,
        [zulu_version_id, alpha_version_id],
        project_id=project.id,
        create_worklogs=False,
    )
    batch_id = created["batch_id"]

    def listed(sort: str) -> list[dict]:
        """模拟任务列表响应中的记录数据。"""
        response = client.get(
            IMPORTS_API,
            params={"batch_id": batch_id, "sort": sort, "pageSize": 200},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        return response.json()["items"]

    assert [task["document_title"] for task in listed("document_title")] == ["Alpha", "Zulu"]
    assert [task["document_title"] for task in listed("-document_title")] == ["Zulu", "Alpha"]
    by_time = listed("-created_at")
    assert [(task["created_at"], task["id"]) for task in by_time] == sorted(
        ((task["created_at"], task["id"]) for task in by_time),
        reverse=True,
    )


def test_commit_task_rejects_non_half_day_precision(
    client,
    auth_headers,
    project,
):
    """验证确认任务会拒绝非半天精度的人天。"""
    _, version_id = _upload_document(
        client,
        auth_headers,
        "# 精度校验\n\n## 2026-10-30 周四\n\n- [ ] 人天必须按半天递增（1天）\n",
        "精度校验.md",
        project_id=project.id,
    )
    task_id = _create_tasks(
        client,
        auth_headers,
        [version_id],
        project_id=project.id,
    )["tasks"][0]["id"]

    response = client.post(
        f"{IMPORTS_API}/{task_id}/commit",
        json={
            "project_id": project.id,
            "create_worklogs": True,
            "entries": [
                {
                    "title": "半天以下的人天",
                    "type": "requirement",
                    "estimated_days": 0.1,
                    "work_days": 0.1,
                }
            ],
        },
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers).json()["status"] == "awaiting_confirmation"


def test_commit_task_failure_rolls_back_records_and_links(
    client,
    auth_headers,
    project,
    db_session,
    monkeypatch,
):
    """验证确认失败会回滚记录和资料关联。"""
    _, version_id = _upload_document(
        client,
        auth_headers,
        "# 问题记录\n\n## 2026-10-30 周四\n\n- [ ] 这个任务必须整体失败（2天）\n",
        "整体回滚.md",
        project_id=project.id,
    )
    created = _create_tasks(
        client,
        auth_headers,
        [version_id],
        project_id=project.id,
        create_worklogs=False,
    )
    task_id = created["tasks"][0]["id"]
    detail = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers).json()
    draft_entry = detail["draft"]["entries"][0]

    original_add = db_session.add

    def fail_import_item(instance):
        """模拟入库记录时发生失败。"""
        if isinstance(instance, LibraryImportItem):
            raise RuntimeError("模拟任务明细写入失败")
        return original_add(instance)

    monkeypatch.setattr(db_session, "add", fail_import_item)
    with pytest.raises(RuntimeError, match="模拟任务明细写入失败"):
        client.post(
            f"{IMPORTS_API}/{task_id}/commit",
            json={
                "project_id": project.id,
                "create_worklogs": False,
                "entries": [
                    {
                        "title": draft_entry["title"],
                        "type": "issue",
                        "description": draft_entry["description"],
                        "raw_text": draft_entry["raw_text"],
                        "status": "pending",
                        "priority": "high",
                    }
                ],
            },
            headers=auth_headers,
        )

    db_session.expire_all()
    assert db_session.query(Item).count() == 0
    task = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers).json()
    assert task["status"] == "failed"
    assert task["items"] == []


def test_parse_failure_isolated_and_retry_recovers(
    client,
    auth_headers,
    project,
    monkeypatch,
):
    """验证单个解析失败不影响其他任务且可以重试恢复。"""
    _, first_version_id = _upload_document(
        client,
        auth_headers,
        "# 需求\n\n## 2026-10-30 周四\n\n- [ ] 第一条可以正常解析（1天）\n",
        "正常解析.md",
        project_id=project.id,
    )
    second_document_id, second_version_id = _upload_document(
        client,
        auth_headers,
        "# 需求\n\n## 2026-10-30 周四\n\n- [ ] 第二条第一次故意失败（1天）\n",
        "失败重试.md",
        project_id=project.id,
    )
    original = document_import_service.parse_import
    should_fail = True

    def flaky_parse(db, document: LibraryDocument, **kwargs):
        """模拟首次解析失败、后续成功的解析过程。"""
        nonlocal should_fail
        if document.id == second_document_id and should_fail:
            should_fail = False
            raise RuntimeError("模拟解析进程异常")
        return original(db, document, **kwargs)

    monkeypatch.setattr(document_import_service, "parse_import", flaky_parse)
    created = _create_tasks(
        client,
        auth_headers,
        [first_version_id, second_version_id],
        project_id=project.id,
    )
    listed = client.get(
        IMPORTS_API,
        params={"batch_id": created["batch_id"]},
        headers=auth_headers,
    ).json()["items"]
    by_document = {task["document_id"]: task for task in listed}

    assert by_document[second_document_id]["status"] == "failed"
    assert "模拟解析进程异常" in by_document[second_document_id]["error"]
    healthy = next(task for task in listed if task["document_id"] != second_document_id)
    assert healthy["status"] == "awaiting_confirmation"

    retried = client.post(
        f"{IMPORTS_API}/{by_document[second_document_id]['id']}/retry",
        headers=auth_headers,
    )
    assert retried.status_code == 202, retried.text
    recovered = client.get(
        f"{IMPORTS_API}/{by_document[second_document_id]['id']}",
        headers=auth_headers,
    )
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "awaiting_confirmation"
    assert recovered.json()["draft"]["entry_count"] >= 1


def test_stale_parsing_and_committing_tasks_can_be_retried(
    client,
    auth_headers,
    project,
    db_session,
):
    """验证卡在解析或提交状态的任务可以重试。"""
    _, version_id = _upload_document(
        client,
        auth_headers,
        "# 超时恢复\n\n## 2026-10-30 周四\n\n- [ ] 进程中断后仍可重新解析（1天）\n",
        "超时恢复.md",
        project_id=project.id,
    )
    task_id = _create_tasks(
        client,
        auth_headers,
        [version_id],
        project_id=project.id,
    )["tasks"][0]["id"]

    # 入库阶段只要还在刷新 updated_at，就不能因为 started_at 较早被误判为卡死。
    fresh = db_session.execute(
        update(LibraryImportTask)
        .where(LibraryImportTask.id == task_id)
        .values(
            status="committing",
            started_at=utcnow() - timedelta(seconds=library_policy.IMPORT_TASK_STALE_SECONDS + 1),
            updated_at=utcnow(),
        )
    )
    assert fresh.rowcount == 1
    db_session.commit()
    healthy = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers)
    assert healthy.status_code == 200, healthy.text
    assert healthy.json()["status"] == "committing"

    for status in ("parsing", "committing"):
        stale_at = utcnow() - timedelta(
            seconds=library_policy.IMPORT_TASK_STALE_SECONDS + 1
        )
        db_session.execute(
            update(LibraryImportTask)
            .where(LibraryImportTask.id == task_id)
            .values(
                status=status,
                started_at=stale_at,
                updated_at=stale_at,
                finished_at=None,
            )
        )
        db_session.commit()

        detail = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers)
        assert detail.status_code == 200, detail.text
        assert detail.json()["status"] == "failed"
        assert "处理超时" in detail.json()["error"]

        retried = client.post(f"{IMPORTS_API}/{task_id}/retry", headers=auth_headers)
        assert retried.status_code == 202, retried.text
        db_session.expire_all()
        recovered = client.get(f"{IMPORTS_API}/{task_id}", headers=auth_headers)
        assert recovered.json()["status"] == "awaiting_confirmation"


def test_worker_lease_recovery_requeues_interrupted_parse(
    client,
    auth_headers,
    project,
    db_session,
):
    """验证 Worker 租约过期后会重新排队中断的解析任务。"""
    _, version_id = _upload_document(
        client,
        auth_headers,
        "# 解析租约\n\n## 2026-10-30 周四\n\n- [ ] Worker 重启后继续解析（1天）\n",
        "解析租约.md",
        project_id=project.id,
    )
    task_id = _create_tasks(
        client,
        auth_headers,
        [version_id],
        project_id=project.id,
    )["tasks"][0]["id"]

    task = db_session.get(LibraryImportTask, task_id)
    task.status = "parsing"
    task.started_at = utcnow() - timedelta(minutes=5)
    job = db_session.execute(
        select(LibraryJob)
        .where(LibraryJob.kind == "import_parse")
        .order_by(LibraryJob.id.desc())
        .limit(1)
    ).scalar_one()
    job.status = "running"
    job.locked_by = "dead-worker"
    job.lease_until = utcnow() - timedelta(seconds=1)
    job.attempts = 1
    job.max_attempts = 2
    db_session.commit()

    claimed = library_jobs.claim_job(db_session, "recovery-worker")
    assert claimed is not None
    db_session.expire_all()
    assert db_session.get(LibraryImportTask, task_id).status == "queued"
    assert db_session.get(LibraryJob, job.id).status == "running"


def test_invalid_version_does_not_block_tasks(
    client,
    auth_headers,
    project,
):
    """验证无效资料版本会被单独报告且不阻塞有效任务。"""
    _, version_id = _upload_document(
        client,
        auth_headers,
        "# 需求\n\n## 2026-10-30 周四\n\n- [ ] 有效资料继续入队（1天）\n",
        "有效资料.md",
        project_id=project.id,
    )

    created = _create_tasks(client, auth_headers, [version_id, 999999])
    assert len(created["tasks"]) == 1
    assert created["errors"]

    listed = client.get(
        IMPORTS_API,
        params={"batch_id": created["batch_id"]},
        headers=auth_headers,
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 1


@pytest.mark.parametrize("lease_lost", [False, True])
def test_worker_retries_and_only_current_lease_publishes(client, auth_headers, db_session, monkeypatch, lease_lost):
    """重试重新执行解析，同一个 Worker 也无法使用上一次领取凭证提交。"""
    _, version_id = _upload_document(client, auth_headers, "# 复测\n\n- [ ] 解析任务（1天）\n", "worker.md")
    monkeypatch.setattr(settings, "library_inline_processing", False)
    task_id = _create_tasks(client, auth_headers, [version_id])["tasks"][0]["id"]
    first = library_jobs.claim_job(db_session, "worker")
    assert first is not None
    job_id = first.id
    original = document_import_service.parse_import
    calls = 0

    def parse(db, document, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            if not lease_lost:
                raise RuntimeError("模拟临时失败")
            with Session(db.get_bind()) as other:
                other_job = other.get(LibraryJob, job_id)
                other_job.lease_until = utcnow() - timedelta(seconds=1)
                other.commit()
                claimed = library_jobs.claim_job(other, "worker")
                assert claimed is not None and claimed.attempts == 2
        return original(db, document, **kwargs)

    monkeypatch.setattr(document_import_service, "parse_import", parse)
    library_jobs.run_job(db_session, first)
    db_session.expire_all()
    job, task = db_session.get(LibraryJob, job_id), db_session.get(LibraryImportTask, task_id)
    assert task.status == "queued"
    assert task.draft is None
    if lease_lost:
        assert job.status == "running" and job.attempts == 2
    else:
        assert job.status == "queued" and job.attempts == 1
        job.available_at = utcnow() - timedelta(seconds=1)
        db_session.commit()
        job = library_jobs.claim_job(db_session, "worker")
        assert job is not None and job.attempts == 2
    library_jobs.run_job(db_session, job)
    db_session.expire_all()
    assert calls == 2
    assert db_session.get(LibraryJob, job_id).status == "done"
    assert db_session.get(LibraryImportTask, task_id).status == "awaiting_confirmation"


def test_stale_commit_cannot_write_after_retry(client, auth_headers, project, admin_user, db_session, monkeypatch):
    """原请求停在入库状态提交和写入之间，重试成功后原请求无法继续。"""
    _, version_id = _upload_document(
        client, auth_headers, "# 需求\n\n- [ ] 超时重试（1天）\n", "超时提交.md", project_id=project.id
    )
    task_id = _create_tasks(client, auth_headers, [version_id], project_id=project.id)["tasks"][0]["id"]
    payload = LibraryImportTaskCommitRequest.model_validate(
        {
            "entries": [{"title": "只允许入库一次", "type": "requirement", "status": "done", "work_days": 1}],
            "create_worklogs": True,
        }
    )
    original_lock = import_task_service._lock_commit_attempt
    actor_id = admin_user.id

    def recover_before_old_attempt_locks(db, target_id, attempt):
        monkeypatch.setattr(import_task_service, "_lock_commit_attempt", original_lock)
        with Session(db_session.get_bind(), expire_on_commit=False) as other:
            row = other.get(LibraryImportTask, task_id)
            row.updated_at = utcnow() - timedelta(seconds=library_policy.IMPORT_TASK_STALE_SECONDS + 1)
            other.commit()
            assert import_task_service.recover_stale_tasks(other) == 1
            actor = other.get(User, actor_id)
            scope = resolve_data_scope(other, actor)
            job = import_task_service.retry_import_task(other, task_id, actor, scope)
            claimed = library_jobs.claim_inline_job(other, job.id)
            assert claimed is not None
            library_jobs.run_job(other, claimed)
            result = import_task_service.commit_import_task(other, task_id, payload, actor, scope)
            assert result["created"] == result["worklogs"] == 1
        return original_lock(db, target_id, attempt)

    monkeypatch.setattr(import_task_service, "_lock_commit_attempt", recover_before_old_attempt_locks)
    with pytest.raises(HTTPException) as error:
        scope = resolve_data_scope(db_session, admin_user)
        import_task_service.commit_import_task(db_session, task_id, payload, admin_user, scope)
    assert error.value.status_code == 409
    with Session(db_session.get_bind()) as check:
        task = check.get(LibraryImportTask, task_id)
        assert task.status == "completed"
        assert task.created_count == task.worklog_count == 1
        assert len(task.generated_items) == 1
        assert len(check.scalars(select(Worklog)).all()) == 1
