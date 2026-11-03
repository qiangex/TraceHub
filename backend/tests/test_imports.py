"""资料库导入任务：批量创建、草稿持久化、失败隔离和版本固定。"""

import io
from pathlib import Path

import pytest

from app.core.config import settings
from app.models import LibraryDocument
from app.services import library_embeddings, library_service

IMPORTS_API = "/api/v1/imports"
UPLOADS_API = "/api/v1/library/uploads"
DOCUMENTS_API = "/api/v1/library/documents"


@pytest.fixture(autouse=True)
def _import_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "library_inline_processing", True)
    monkeypatch.setattr(library_embeddings, "available", lambda: False)
    monkeypatch.setattr(library_embeddings, "embed_query", lambda _text: None)


def _upload_document(
    client,
    headers: dict[str, str],
    content: str,
    filename: str,
    *,
    project_id: int | None = None,
) -> tuple[int, int]:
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
    draft = client.get(f"{UPLOADS_API}/{draft_id}", headers=headers)
    assert draft.status_code == 200, draft.text
    assert draft.json()["status"] == "resolved", draft.json()["error"]
    document_id = draft.json()["resolved_document_id"]
    document = client.get(f"{DOCUMENTS_API}/{document_id}", headers=headers)
    assert document.status_code == 200, document.text
    return document_id, document.json()["current_version"]["id"]


def _create_tasks(client, headers: dict[str, str], version_ids: list[int], **payload):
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
    document_id, version_id = _upload_document(
        client,
        auth_headers,
        "# 问题记录\n\n## 2026-10-30 周四\n\n- [ ] 登录失败时展示可读提示（2天）【提出人：测试】\n",
        "问题记录.md",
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


def test_one_parse_failure_does_not_block_other_tasks_and_retry_recovers(
    client,
    auth_headers,
    project,
    monkeypatch,
):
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
    original = library_service.parse_import
    should_fail = True

    def flaky_parse(db, document: LibraryDocument, **kwargs):
        nonlocal should_fail
        if document.id == second_document_id and should_fail:
            should_fail = False
            raise RuntimeError("模拟解析进程异常")
        return original(db, document, **kwargs)

    monkeypatch.setattr(library_service, "parse_import", flaky_parse)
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


def test_invalid_version_is_reported_without_blocking_valid_tasks(
    client,
    auth_headers,
    project,
):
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
