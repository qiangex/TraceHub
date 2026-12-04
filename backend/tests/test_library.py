"""资料库：上传、版本、预览、记录依据与检索。"""

import base64
import hashlib
import io
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import library_policy
from app.core.config import settings
from app.core.data_scope import DataScope, resolve_data_scope
from app.core.security import create_access_token, hash_password
from app.core.storage import document_original_key, document_prefix, get_storage
from app.db.base import utcnow
from app.models import (
    Dept,
    Item,
    LibraryChunk,
    LibraryDocument,
    LibraryDraft,
    LibraryEvent,
    LibraryImportTask,
    LibraryItemLink,
    LibraryJob,
    LibraryVersion,
    Menu,
    Role,
    User,
    Worklog,
)
from app.schemas.ledger.item import ItemCreate
from app.schemas.library import LibraryUploadResolveRequest
from app.services.ledger import item as item_service
from app.services.library import document as document_service
from app.services.library import (
    embeddings as library_embeddings,
)
from app.services.library import (
    extract as library_extract,
)
from app.services.library import (
    jobs as library_jobs,
)
from app.services.library import (
    ocr as library_ocr,
)
from app.services.library import (
    search as library_search,
)
from app.services.library import (
    storage as library_storage,
)
from app.services.library import (
    upload as upload_service,
)
from app.services.library import version as version_service

UPLOAD_API = "/api/v1/library/uploads"
DOCUMENTS_API = "/api/v1/library/documents"


@pytest.fixture(autouse=True)
def _library_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """测试不下载向量模型，文件也只落在当前用例的临时目录。"""
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    monkeypatch.setattr(settings, "library_inline_processing", True)
    monkeypatch.setattr(library_embeddings, "is_available", lambda: False)
    monkeypatch.setattr(library_embeddings, "embed_query", lambda _text: None)


def _upload(
    client,
    headers: dict[str, str],
    content: bytes,
    filename: str,
    *,
    content_type: str = "application/octet-stream",
    **data,
):
    """上传测试资料并返回上传结果。"""
    response = client.post(
        UPLOAD_API,
        files={"file": (filename, io.BytesIO(content), content_type)},
        data={key: str(value) for key, value in data.items() if value is not None},
        headers=headers,
    )
    assert response.status_code == 202, response.text
    return response.json()["draft"]


def _draft(client, headers: dict[str, str], draft_id: int) -> dict:
    """构造资料上传草稿。"""
    response = client.get(UPLOAD_API, headers=headers)
    assert response.status_code == 200, response.text
    drafts = {draft["id"]: draft for draft in response.json()}
    assert draft_id in drafts, f"上传暂存 {draft_id} 不存在: {sorted(drafts)}"
    return drafts[draft_id]


def _document(client, headers: dict[str, str], document_id: int) -> dict:
    """创建测试资料主记录。"""
    response = client.get(f"{DOCUMENTS_API}/{document_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _create_import_task(
    client,
    headers: dict[str, str],
    version_id: int,
    **payload,
) -> dict:
    """创建资料导入任务。"""
    response = client.post(
        "/api/v1/library/import-tasks",
        json={"version_ids": [version_id], "mode": "rule", **payload},
        headers=headers,
    )
    assert response.status_code == 202, response.text
    return response.json()["tasks"][0]


def _import_task(client, headers: dict[str, str], task_id: int) -> dict:
    """返回可用的导入任务。"""
    response = client.get(f"/api/v1/library/import-tasks/{task_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _commit_import_task(
    client,
    headers: dict[str, str],
    task_id: int,
    entries: list[dict],
    **payload,
):
    """确认导入任务并返回结果。"""
    return client.post(
        f"/api/v1/library/import-tasks/{task_id}/commit",
        json={"entries": entries, **payload},
        headers=headers,
    )


def test_markdown_upload_preview_search_and_recycle(
    client,
    auth_headers,
    db_session,
    project,
):
    """验证 Markdown 资料的上传、预览、检索和回收流程。"""
    content = """# 借阅需求

## 目标

借阅单增加密级校验，并在失败时保留原文。

## 验收

- 普通用户提交时自动校验。
- 校验失败可以追溯到具体字段。
""".encode()
    draft = _upload(
        client,
        auth_headers,
        content,
        "借阅需求.md",
        project_id=project.id,
        category="requirement",
        content_type="text/markdown",
    )
    processed = _draft(client, auth_headers, draft["id"])

    assert processed["status"] == "resolved", processed["error"]
    document_id = processed["resolved_document_id"]
    document = _document(client, auth_headers, document_id)
    assert document["title"] == "借阅需求"
    assert document["project_id"] == project.id
    assert document["version_count"] == 1
    assert document["current_version"]["version_no"] == 1
    version = db_session.get(LibraryVersion, document["current_version"]["id"])
    assert version.storage_key == document_original_key(document_id, 1, ".md")
    assert get_storage().exists(version.storage_key)
    assert list(get_storage().iter_objects("stage")) == []

    listed = client.get(DOCUMENTS_API, headers=auth_headers)
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 1

    preview = client.get(f"{DOCUMENTS_API}/{document_id}/preview", headers=auth_headers)
    assert preview.status_code == 200, preview.text
    assert preview.json()["kind"] == "markdown"
    assert "密级校验" in preview.json()["text"]

    hits = library_search.search_documents(db_session, "密级校验")
    assert len(hits) == 1
    assert hits[0].version.version_no == 1
    assert hits[0].score > 0
    assert hits[0].version.ocr_status != "done"

    filename_hits = library_search.search_documents(
        db_session,
        "借阅需求.md",
        project_id=project.id,
        extension="md",
    )
    assert len(filename_hits) == 1
    assert filename_hits[0].match_type == "filename"

    ask = client.post(
        "/api/v1/ai/ask",
        json={"question": "密级校验", "use_llm": False},
        headers=auth_headers,
    )
    assert ask.status_code == 200, ask.text
    assert ask.json()["document_total"] == 1
    assert ask.json()["documents"][0]["document"]["title"] == "借阅需求"
    assert "资料库命中" in ask.json()["answer"]

    deleted = client.delete(f"{DOCUMENTS_API}/{document_id}", headers=auth_headers)
    assert deleted.status_code == 200, deleted.text
    assert client.get(DOCUMENTS_API, headers=auth_headers).json()["total"] == 0
    trash = client.get(DOCUMENTS_API, params={"deleted": "true"}, headers=auth_headers).json()
    assert trash["total"] == 1

    restored = client.post(f"{DOCUMENTS_API}/{document_id}/restore", headers=auth_headers)
    assert restored.status_code == 200, restored.text
    assert restored.json()["status"] == "active"


def test_archived_project_cannot_accept_new_library_uploads(
    client,
    auth_headers,
    project,
):
    """验证已归档项目不能上传新资料。"""
    archived = client.patch(
        f"/api/v1/ledger/projects/{project.id}",
        json={"status": "archived"},
        headers=auth_headers,
    )
    assert archived.status_code == 200, archived.text

    response = client.post(
        UPLOAD_API,
        files={"file": ("归档项目资料.md", io.BytesIO(b"# archived"), "text/markdown")},
        data={"project_id": str(project.id), "category": "requirement"},
        headers=auth_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "项目不存在"


def test_document_question_extracts_terms_from_natural_sentence(
    client,
    auth_headers,
    project,
):
    """「找接口规范里的权限校验要求」应拆出有效检索词，而不是整句去匹配原文。"""
    draft = _upload(
        client,
        auth_headers,
        "# 接口规范\n\n## 权限校验\n\n接口调用失败时保留原始错误码。\n".encode(),
        "接口规范.md",
        project_id=project.id,
        category="requirement",
        content_type="text/markdown",
    )
    _draft(client, auth_headers, draft["id"])

    ask = client.post(
        "/api/v1/ai/ask",
        json={"question": "找接口规范里的权限校验要求", "use_llm": False},
        headers=auth_headers,
    )

    assert ask.status_code == 200, ask.text
    body = ask.json()
    assert body["document_total"] == 1
    assert body["documents"][0]["document"]["title"] == "接口规范"
    assert "具体片段见下方原文线索" in body["answer"]
    assert "接口调用失败时保留原始错误码" not in body["answer"]


def test_archived_project_rejects_new_version(
    client,
    auth_headers,
    project,
):
    """验证已归档项目不能为已有资料追加版本。"""
    draft = _upload(
        client,
        auth_headers,
        "# 归档前资料\n\n首版内容。\n".encode(),
        "归档前资料.md",
        project_id=project.id,
        category="requirement",
    )
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]

    archived = client.patch(
        f"/api/v1/ledger/projects/{project.id}",
        json={"status": "archived"},
        headers=auth_headers,
    )
    assert archived.status_code == 200, archived.text

    response = client.post(
        UPLOAD_API,
        files={
            "file": (
                "归档前资料-v2.md",
                io.BytesIO("# 归档前资料\n\n第二版内容。\n".encode()),
                "text/markdown",
            )
        },
        data={"target_document_id": str(document_id), "category": "requirement"},
        headers=auth_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "项目不存在"

    versions = client.get(f"{DOCUMENTS_API}/{document_id}/versions", headers=auth_headers)
    assert versions.status_code == 200, versions.text
    assert len(versions.json()) == 1


def test_reader_opens_linked_record_read_only(
    client,
    auth_headers,
    db_session,
    project,
):
    """验证资料库读者只能读取已关联记录且不能写记录。"""
    content = "# 关联依据\n\n这份资料用于验证只读记录详情。\n".encode()
    draft = _upload(client, auth_headers, content, "关联依据.md", project_id=project.id)
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]
    version_id = _document(client, auth_headers, document_id)["current_version"]["id"]

    task = _create_import_task(
        client,
        auth_headers,
        version_id,
        project_id=project.id,
        create_worklogs=False,
    )
    assert _import_task(client, auth_headers, task["id"])["status"] == "awaiting_confirmation"
    imported = _commit_import_task(
        client,
        auth_headers,
        task["id"],
        [{"title": "被资料引用的记录", "type": "requirement", "status": "pending"}],
    )
    assert imported.status_code == 200, imported.text
    linked_item_id = imported.json()["items"][0]["id"]
    unlinked = client.post(
        "/api/v1/ledger/items",
        json={"title": "未被资料引用的记录", "type": "requirement", "project_id": project.id},
        headers=auth_headers,
    )
    assert unlinked.status_code == 201, unlinked.text
    unlinked_item_id = unlinked.json()["id"]

    library_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "library_documents")
    ).scalar_one()
    role = Role(role_name="资料库读者", role_key="libread", role_sort=20, status="0", data_scope="1")
    role.menus.append(library_menu)
    user = User(
        username="library-reader",
        display_name="资料库读者",
        hashed_password=hash_password("pass1234"),
        dept_id=project.dept_id,
    )
    user.roles.append(role)
    db_session.add(user)
    db_session.commit()

    login = client.post("/api/v1/system/auth/login", json={"username": "library-reader", "password": "pass1234"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get("/api/v1/ledger/items", headers=headers).status_code == 403
    assert client.get(f"/api/v1/ledger/items/{linked_item_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/ledger/items/{unlinked_item_id}", headers=headers).status_code == 404
    assert (
        client.get(
            "/api/v1/ledger/worklogs",
            params={"item_id": linked_item_id},
            headers=headers,
        ).status_code
        == 200
    )
    assert client.get("/api/v1/ledger/worklogs", headers=headers).status_code == 403
    assert (
        client.get(
            "/api/v1/ledger/worklogs",
            params={"item_id": unlinked_item_id},
            headers=headers,
        ).status_code
        == 404
    )

    assert (
        client.patch(
            f"/api/v1/ledger/items/{linked_item_id}",
            json={"title": "不应写入"},
            headers=headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/ledger/items/{linked_item_id}/logs",
            json={"body": "不应写入"},
            headers=headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/ledger/items/{linked_item_id}/attachments",
            files={"file": ("note.txt", b"read only", "text/plain")},
            headers=headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/ledger/worklogs",
            json={"item_id": linked_item_id, "work_date": "2026-10-30", "days": 1},
            headers=headers,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/ledger/items/{linked_item_id}", headers=headers).status_code == 403


def test_exact_duplicate_is_not_silently_archived(client, auth_headers, project):
    """验证完全重复的资料不会被静默归档。"""
    content = "# 同名资料\n\n这是完全相同的一份文件。\n".encode()
    first = _upload(client, auth_headers, content, "资料.md", project_id=project.id)
    assert _draft(client, auth_headers, first["id"])["status"] == "resolved"

    second = _upload(client, auth_headers, content, "复制-资料.md", project_id=project.id)
    duplicate = _draft(client, auth_headers, second["id"])
    assert duplicate["status"] == "duplicate"
    assert duplicate["candidate_document_id"] is not None

    ignored = client.post(
        f"{UPLOAD_API}/{second['id']}/resolve",
        json={"action": "ignore"},
        headers=auth_headers,
    )
    assert ignored.status_code == 200, ignored.text
    assert client.get(DOCUMENTS_API, headers=auth_headers).json()["total"] == 1


def test_upload_route_rejects_oversize_before_writing(client, auth_headers, monkeypatch):
    """验证上传接口在写文件前就拒绝超大文件。"""
    monkeypatch.setattr(settings, "max_upload_mb", 0)

    response = client.post(
        UPLOAD_API,
        files={"file": ("too-large.md", b"x", "text/markdown")},
        headers=auth_headers,
    )

    assert response.status_code == 413
    assert "超过" in response.json()["detail"]


def test_similar_named_update_auto_merges_and_can_be_split(client, auth_headers, project, db_session):
    """验证同名更新会自动合并且可以拆分。"""
    first_content = """# 接口规范

## 1. 登录

用户输入账号密码后登录系统。

## 2. 查询

支持按编号查询档案。
""".encode()
    first = _upload(client, auth_headers, first_content, "接口规范.md", project_id=project.id)
    document_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]

    second_content = first_content.replace("支持按编号查询档案。".encode(), "支持按编号和名称查询档案。".encode())
    second = _upload(client, auth_headers, second_content, "接口规范-v2.md", project_id=project.id)
    merged = _draft(client, auth_headers, second["id"])

    assert merged["status"] == "resolved", merged["error"]
    assert merged["resolved_document_id"] == document_id
    document = _document(client, auth_headers, document_id)
    assert document["version_count"] == 2
    assert [version["version_no"] for version in document["versions"]] == [2, 1]

    latest = document["versions"][0]
    split = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions/{latest['id']}/split",
        headers=auth_headers,
    )
    assert split.status_code == 200, split.text
    assert split.json()["version_count"] == 1
    assert split.json()["versions"][0]["version_no"] == 1
    assert _document(client, auth_headers, document_id)["version_count"] == 1
    split_event = db_session.execute(
        select(LibraryEvent)
        .where(LibraryEvent.document_id == document_id, LibraryEvent.kind == "split_out")
        .order_by(LibraryEvent.id.desc())
    ).scalar_one()
    assert split_event.message == f"V{latest['version_no']} 已拆分为独立资料"


def test_search_can_include_historical_versions_on_demand(client, auth_headers, db_session, project):
    """验证检索可以按需包含历史版本。"""
    v1 = "# 旧版接口说明\n\n旧版密级校验要求必须在错误响应中保留原文。\n".encode()
    draft = _upload(client, auth_headers, v1, "接口说明.md", project_id=project.id)
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]

    v2 = "# 接口说明\n\n新版只保留状态码，不再保留原始错误内容。\n".encode()
    version = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions",
        files={"file": ("接口说明-v2.md", io.BytesIO(v2), "text/markdown")},
        headers=auth_headers,
    )
    assert version.status_code == 202, version.text
    assert _draft(client, auth_headers, version.json()["draft"]["id"])["status"] == "resolved"

    assert library_search.search_documents(db_session, "旧版密级校验") == []

    documents = library_search.search_documents(db_session, "旧版密级校验", include_history=True)
    assert len(documents) == 1
    assert documents[0].version.version_no == 1
    assert documents[0].match_type == "keyword"


def test_history_search_keeps_distinct_version_hits(client, auth_headers, db_session, project):
    """验证历史检索会保留不同版本的独立命中。"""
    v1 = "# 归档规则\n\n旧版要求在密级校验失败时保留完整原文。\n".encode()
    draft = _upload(client, auth_headers, v1, "归档规则.md", project_id=project.id)
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]

    v2 = "# 归档规则\n\n新版要求密级校验失败时记录错误码和脱敏摘要。\n".encode()
    version = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions",
        files={"file": ("归档规则-v2.md", io.BytesIO(v2), "text/markdown")},
        headers=auth_headers,
    )
    assert version.status_code == 202, version.text
    assert _draft(client, auth_headers, version.json()["draft"]["id"])["status"] == "resolved"

    hits = library_search.search_documents(db_session, "密级校验", include_history=True)
    assert {hit.version.version_no for hit in hits} == {1, 2}


def test_sheet_preview_and_manual_version(client, auth_headers, project):
    """验证表格预览和手工新增版本。"""
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "需求清单"
    sheet.append(["编号", "标题", "状态"])
    sheet.append(["REQ-1", "登录优化", "待处理"])
    buffer = io.BytesIO()
    workbook.save(buffer)

    draft = _upload(
        client,
        auth_headers,
        buffer.getvalue(),
        "需求清单.xlsx",
        project_id=project.id,
        category="requirement",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    processed = _draft(client, auth_headers, draft["id"])
    document_id = processed["resolved_document_id"]

    preview = client.get(f"{DOCUMENTS_API}/{document_id}/preview", headers=auth_headers)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["kind"] == "sheet"
    assert body["sheets"][0]["name"] == "需求清单"
    assert body["sheets"][0]["rows"][1] == ["REQ-1", "登录优化", "待处理"]

    version = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions",
        files={
            "file": (
                "需求清单.xlsx",
                io.BytesIO(buffer.getvalue()),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"version_note": "补充一版"},
        headers=auth_headers,
    )
    assert version.status_code == 202, version.text
    uploaded_version = _draft(client, auth_headers, version.json()["draft"]["id"])
    assert uploaded_version["status"] == "resolved", uploaded_version["error"]
    assert uploaded_version["resolved_document_id"] == document_id, uploaded_version

    updated = _document(client, auth_headers, document_id)
    assert updated["version_count"] == 2
    assert updated["current_version"]["version_note"] == "补充一版"


def test_legacy_xls_uses_cached_workbook(
    client,
    auth_headers,
    project,
    monkeypatch,
):
    """API 进程不应为了 XLS 预览和导入再次依赖 LibreOffice。"""
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "旧版表格"
    sheet.append(["工作内容", "子模块/拆分项", "工作量（人天）"])
    sheet.append(["缓存转换结果", "Worker 只转换一次", 1])
    buffer = io.BytesIO()
    workbook.save(buffer)
    converted = buffer.getvalue()
    conversion_calls = 0

    def convert_once(*_args, **_kwargs):
        """让兼容转换只执行一次并返回缓存结果。"""
        nonlocal conversion_calls
        conversion_calls += 1
        return converted

    monkeypatch.setattr(library_extract, "_convert_bytes", convert_once)
    draft = _upload(
        client,
        auth_headers,
        b"legacy xls placeholder",
        "旧版需求清单.xls",
        project_id=project.id,
        category="requirement",
    )
    processed = _draft(client, auth_headers, draft["id"])
    assert processed["status"] == "resolved", processed["error"]
    document_id = processed["resolved_document_id"]
    version_id = _document(client, auth_headers, document_id)["current_version"]["id"]

    preview = client.get(f"{DOCUMENTS_API}/{document_id}/preview", headers=auth_headers)
    assert preview.status_code == 200, preview.text
    assert preview.json()["kind"] == "sheet"
    assert preview.json()["sheets"][0]["rows"][1] == ["缓存转换结果", "Worker 只转换一次", "1"]
    assert conversion_calls == 1

    task = _create_import_task(client, auth_headers, version_id)
    parsed = _import_task(client, auth_headers, task["id"])
    assert parsed["status"] == "awaiting_confirmation", parsed["error"]
    assert parsed["draft"]["entry_count"] >= 1
    assert conversion_calls == 1


def test_import_keeps_evidence_on_source_version(
    client,
    auth_headers,
    project,
):
    """验证导入创建记录后证据仍指向原资料版本。"""
    content = """# 问题记录

## 2026-10-30 周四

- [ ] 登录失败时展示可读提示并保留错误码（2天）【提出人：测试】
""".encode()
    draft = _upload(client, auth_headers, content, "问题记录.md", project_id=project.id)
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]
    document = _document(client, auth_headers, document_id)
    version_id = document["current_version"]["id"]

    task = _create_import_task(
        client,
        auth_headers,
        version_id,
        project_id=project.id,
        create_worklogs=False,
    )
    parsed = _import_task(client, auth_headers, task["id"])
    assert parsed["status"] == "awaiting_confirmation", parsed["error"]
    assert parsed["draft"]["entry_count"] == 1

    committed = _commit_import_task(
        client,
        auth_headers,
        task["id"],
        [
            {
                "title": "登录失败时展示可读提示并保留错误码",
                "type": "issue",
                "status": "pending",
                "priority": "high",
            }
        ],
    )
    assert committed.status_code == 200, committed.text
    item_id = committed.json()["items"][0]["id"]

    links = client.get(f"/api/v1/library/items/{item_id}/links", headers=auth_headers)
    assert links.status_code == 200, links.text
    assert len(links.json()) == 1
    assert links.json()[0]["version_id"] == version_id
    assert links.json()[0]["relation_type"] == "source"
    document_links = client.get(f"{DOCUMENTS_API}/{document_id}/links", headers=auth_headers)
    assert document_links.status_code == 200, document_links.text
    assert document_links.json()[0]["item"]["id"] == item_id

    version = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions",
        files={"file": ("问题记录-v2.md", io.BytesIO(content + b"\n- [ ] new item\n"), "text/markdown")},
        headers=auth_headers,
    )
    assert version.status_code == 202, version.text
    uploaded_version = _draft(client, auth_headers, version.json()["draft"]["id"])
    assert uploaded_version["status"] == "resolved", uploaded_version["error"]

    updated = _document(client, auth_headers, document_id)
    assert updated["current_version"]["version_no"] == 2
    links = client.get(f"/api/v1/library/items/{item_id}/links", headers=auth_headers)
    assert links.json()[0]["version_id"] == version_id


def test_similarity_medium_score_requires_confirmation(client, auth_headers, project, monkeypatch):
    """验证中等相似度需要人工确认是否合并。"""
    first = _upload(client, auth_headers, "# 需求 A\n\nfirst body".encode(), "需求A.md", project_id=project.id)
    first_document_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    document = _document(client, auth_headers, first_document_id)

    from app.services.library import match as library_match

    candidate_document = LibraryDocument(
        id=first_document_id,
        title=document["title"],
        project_id=project.id,
        dept_id=document["dept_id"],
        category=document["category"],
        status="active",
    )
    candidate = library_match.MatchCandidate(
        document=candidate_document,
        version=None,
        score=0.80,
        content_score=0.7,
        name_score=0.7,
        structure_score=0.7,
        reason={"content_similarity": 0.7, "filename_similarity": 0.7},
    )
    monkeypatch.setattr(library_match, "find_candidates", lambda *args, **kwargs: [candidate])

    second = _upload(client, auth_headers, b"# Need B\n\nsecond body", "another.md", project_id=project.id)
    pending = _draft(client, auth_headers, second["id"])
    assert pending["status"] == "needs_confirmation"
    assert pending["candidate_document_id"] == first_document_id

    resolved = client.post(
        f"{UPLOAD_API}/{second['id']}/resolve",
        json={"action": "new_document", "title": "独立需求"},
        headers=auth_headers,
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["id"] != first_document_id


def test_similar_upload_requires_confirmation(
    client,
    auth_headers,
    project,
    monkeypatch,
):
    """真实日期版本可能改稿较多；文件名一致时仍应进入人工确认，而不是直接另起资料。"""
    first = _upload(client, auth_headers, b"# old\n\nfirst body", "借阅需求20261015.md", project_id=project.id)
    first_document_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    document = _document(client, auth_headers, first_document_id)

    from app.services.library import match as library_match

    candidate_document = LibraryDocument(
        id=first_document_id,
        title=document["title"],
        project_id=project.id,
        dept_id=document["dept_id"],
        category=document["category"],
        status="active",
    )
    candidate = library_match.MatchCandidate(
        document=candidate_document,
        version=None,
        score=0.63,
        content_score=0.42,
        name_score=1.0,
        structure_score=0.5,
        reason={"content_similarity": 0.42, "filename_similarity": 1.0},
    )
    monkeypatch.setattr(library_match, "find_candidates", lambda *args, **kwargs: [candidate])

    second = _upload(
        client,
        auth_headers,
        b"# new\n\nsubstantially changed body",
        "借阅需求20261016.md",
        project_id=project.id,
    )
    pending = _draft(client, auth_headers, second["id"])
    assert pending["status"] == "needs_confirmation"
    assert pending["candidate_document_id"] == first_document_id


def test_date_suffixed_documents_can_merge(
    client,
    auth_headers,
    db_session,
    project,
):
    """验证带日期后缀的已有资料可以被识别并合并。"""
    common = (
        "# 档案全在线借阅需求\n\n"
        "## 目标和范围\n\n"
        "借阅申请需要覆盖档案检索、审批、授权和归还全过程，并保留完整操作记录。"
        "普通用户只能看到授权范围内的档案，敏感档案需要额外审批。\n\n"
        "## 业务流程\n\n"
        "申请人选择档案并填写用途，部门负责人审批后由档案管理员授权，"
        "到期后系统自动提醒归还并关闭权限。"
    )
    first_content = (
        common
        + "\n\n## 验收\n\n旧版只验证单人借阅和到期提醒，暂不包含批量授权和流程条件分组。"
    ).encode()
    second_content = (
        common.replace("到期后系统自动提醒归还并关闭权限。", "到期后系统自动提醒归还、关闭权限并生成审计报表。")
        + "\n\n## 新增能力\n\n"
        "新版增加审批流程条件分组、手动检索条件、批量授权、跨部门借阅和更细粒度的审计导出。"
    ).encode()

    first = _upload(
        client,
        auth_headers,
        first_content,
        "档案全在线借阅需求20261015.md",
        project_id=project.id,
        category="requirement",
        content_type="text/markdown",
    )
    target_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]

    second = _upload(
        client,
        auth_headers,
        second_content,
        "档案全在线借阅需求20261016.md",
        project_id=project.id,
        category="requirement",
        content_type="text/markdown",
    )
    pending = _draft(client, auth_headers, second["id"])
    assert pending["status"] == "needs_confirmation", pending
    assert pending["candidate_document_id"] == target_id

    # 模拟旧版本算法已经误拆成独立资料的历史数据。
    split = client.post(
        f"{UPLOAD_API}/{second['id']}/resolve",
        json={"action": "new_document", "title": "档案全在线借阅需求20261016"},
        headers=auth_headers,
    )
    assert split.status_code == 200, split.text
    source_id = split.json()["id"]
    source = _document(client, auth_headers, source_id)
    source_version_id = source["current_version"]["id"]

    candidates = client.get(
        f"{DOCUMENTS_API}/{source_id}/version-candidates",
        headers=auth_headers,
    )
    assert candidates.status_code == 200, candidates.text
    assert candidates.json()[0]["document"]["id"] == target_id
    assert candidates.json()[0]["name_score"] >= library_policy.CONFIRM_NAME_SCORE
    assert candidates.json()[0]["score"] >= library_policy.CONFIRM_NEAR_SCORE

    item = client.post(
        "/api/v1/ledger/items",
        json={"title": "借阅升级依据", "type": "requirement", "project_id": project.id},
        headers=auth_headers,
    )
    assert item.status_code == 201, item.text
    item_id = item.json()["id"]
    linked = client.post(
        f"{DOCUMENTS_API}/{source_id}/links",
        json={"item_id": item_id},
        headers=auth_headers,
    )
    assert linked.status_code == 201, linked.text

    merged = client.post(
        f"{DOCUMENTS_API}/{source_id}/merge-into/{target_id}",
        headers=auth_headers,
    )
    assert merged.status_code == 200, merged.text
    merged_body = merged.json()
    assert merged_body["id"] == target_id
    assert merged_body["version_count"] == 2
    assert [version["version_no"] for version in merged_body["versions"]] == [2, 1]
    assert merged_body["current_version"]["id"] == source_version_id
    assert any(event["kind"] == "merge_in" for event in merged_body["events"])
    assert client.get(f"{DOCUMENTS_API}/{source_id}", headers=auth_headers).status_code == 404
    moved_version = db_session.get(LibraryVersion, source_version_id)
    assert moved_version.storage_key == document_original_key(target_id, 2, ".md")
    assert get_storage().exists(moved_version.storage_key)
    assert list(get_storage().iter_objects(document_prefix(source_id))) == []

    item_links = client.get(f"/api/v1/library/items/{item_id}/links", headers=auth_headers)
    assert item_links.status_code == 200, item_links.text
    assert item_links.json()[0]["document_id"] == target_id
    assert item_links.json()[0]["version_id"] == source_version_id


def test_low_content_similarity_never_auto_merges(
    client,
    auth_headers,
    project,
    monkeypatch,
):
    """验证总分高但正文相似度低时不会自动合并。"""
    first = _upload(client, auth_headers, b"# First\n\nfirst body", "first.md", project_id=project.id)
    first_document_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    document = _document(client, auth_headers, first_document_id)

    from app.services.library import match as library_match

    candidate_document = LibraryDocument(
        id=first_document_id,
        title=document["title"],
        project_id=project.id,
        dept_id=document["dept_id"],
        category=document["category"],
        status="active",
    )
    candidate = library_match.MatchCandidate(
        document=candidate_document,
        version=None,
        score=0.95,
        content_score=0.25,
        name_score=0.95,
        structure_score=0.9,
        reason={"content_similarity": 0.25, "filename_similarity": 0.95},
    )
    monkeypatch.setattr(library_match, "find_candidates", lambda *args, **kwargs: [candidate])

    second = _upload(client, auth_headers, b"# Second\n\nunrelated body", "second.md", project_id=project.id)
    pending = _draft(client, auth_headers, second["id"])
    assert pending["status"] == "needs_confirmation"
    assert pending["candidate_document_id"] == first_document_id


def test_library_scope_isolates_other_departments(
    client,
    auth_headers,
    db_session,
    project,
):
    """验证资料数据范围会隔离其他部门。"""
    own = _upload(client, auth_headers, b"# Scope\n\nprivate", "scope.md", project_id=project.id)
    assert _draft(client, auth_headers, own["id"])["status"] == "resolved"

    library_menu = db_session.execute(select(Menu).where(Menu.route_name == "library_documents")).scalar_one()
    other_dept = Dept(dept_name="资料库外部部门", ancestors="0", order_num=20, status="0")
    role = Role(
        role_name="资料库仅本人",
        role_key="library-self",
        role_sort=20,
        data_scope="5",
        status="0",
    )
    role.menus.append(library_menu)
    user = User(
        username="library-outsider",
        display_name="外部用户",
        hashed_password=hash_password("pass1234"),
        dept=other_dept,
    )
    user.roles.append(role)
    db_session.add(user)
    db_session.commit()

    login = client.post("/api/v1/system/auth/login", json={"username": "library-outsider", "password": "pass1234"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(DOCUMENTS_API, headers=headers).json()["total"] == 0


def test_upload_merge_rejects_out_of_scope_document(
    db_session,
    admin_user,
):
    """验证上传处理不能合并到数据范围外的资料。"""
    own_dept = Dept(dept_name="归并本部门", ancestors="0", order_num=40, status="0")
    other_dept = Dept(dept_name="归并外部部门", ancestors="0", order_num=41, status="0")
    db_session.add_all([own_dept, other_dept])
    db_session.flush()

    role = Role(
        role_name="归并操作员",
        role_key="merge-scope",
        role_sort=40,
        data_scope="3",
        status="0",
    )
    actor = User(
        username="merge-scope-user",
        display_name="归并操作员",
        hashed_password=hash_password("pass1234"),
        dept=own_dept,
        roles=[role],
    )
    target = LibraryDocument(
        title="外部资料",
        dept_id=other_dept.id,
        category="requirement",
        status="active",
    )
    draft = LibraryDraft(
        batch_id="merge-scope-batch",
        dept_id=own_dept.id,
        uploader_id=admin_user.id,
        filename="merge.md",
        storage_key="stage/merge.md",
        extension=".md",
        size=1,
        sha256="0" * 64,
        title="本部门资料",
        category="requirement",
        status="needs_confirmation",
        candidate_document_id=target.id,
    )
    db_session.add_all([actor, target, draft])
    db_session.commit()

    with pytest.raises(HTTPException) as exc:
        upload_service.resolve_upload(
            db_session,
            draft,
            LibraryUploadResolveRequest(action="merge", document_id=target.id),
            actor,
            resolve_data_scope(db_session, actor),
        )
    assert exc.value.status_code == 404


def test_similarity_candidates_stay_in_department(
    db_session,
    admin_user,
    project,
):
    """验证相似资料候选只来自同一部门。"""
    from app.services.library import match as library_match

    other_dept = Dept(dept_name="候选隔离部门", ancestors="0", order_num=30, status="0")
    db_session.add(other_dept)
    db_session.flush()
    document = LibraryDocument(
        title="隔离候选",
        project_id=project.id,
        dept_id=other_dept.id,
        category="requirement",
        status="active",
    )
    db_session.add(document)
    db_session.flush()
    version = LibraryVersion(
        document_id=document.id,
        version_no=1,
        original_filename="隔离候选.md",
        storage_key=document_original_key(document.id, 1, ".md"),
        extension=".md",
        size=20,
        sha256="b" * 64,
        status="ready",
        preview_status="ready",
        ocr_status="not_needed",
        index_status="lexical",
    )
    db_session.add(version)
    db_session.flush()
    db_session.add(
        LibraryChunk(
            version_id=version.id,
            seq=0,
            content="# 隔离候选\n\n权限校验失败时保留原始错误码。",
        )
    )
    document.current_version_id = version.id
    db_session.commit()

    own_dept_candidates = library_match.find_candidates(
        db_session,
        filename="隔离候选-v2.md",
        text="# 隔离候选\n\n权限校验失败时保留原始错误码，并展示可读提示。",
        dept_id=admin_user.dept_id,
        project_id=project.id,
        category="requirement",
        data_scope=None,
    )
    other_dept_candidates = library_match.find_candidates(
        db_session,
        filename="隔离候选-v2.md",
        text="# 隔离候选\n\n权限校验失败时保留原始错误码，并展示可读提示。",
        dept_id=other_dept.id,
        project_id=project.id,
        category="requirement",
        data_scope=None,
    )

    assert own_dept_candidates == []
    assert other_dept_candidates[0].document.id == document.id


def test_links_fk_remains_bound_to_version_table(client, auth_headers, project):
    """关联表必须真的落到版本表，而不是只记一个会随当前版本变化的资料 ID。"""
    draft = _upload(client, auth_headers, b"# Evidence\n\nbody", "evidence.md", project_id=project.id)
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]
    item = client.post(
        "/api/v1/ledger/items",
        json={"title": "关联依据", "project_id": project.id},
        headers=auth_headers,
    )
    assert item.status_code == 201, item.text
    document = _document(client, auth_headers, document_id)
    version_id = document["current_version"]["id"]

    link = client.post(
        f"{DOCUMENTS_API}/{document_id}/links",
        json={"item_id": item.json()["id"], "version_id": version_id, "relation_type": "evidence"},
        headers=auth_headers,
    )
    assert link.status_code == 201, link.text
    row = client.get(f"/api/v1/library/items/{item.json()['id']}/links", headers=auth_headers).json()[0]
    assert row["version_id"] == version_id
    assert row["document_id"] == document_id


def test_pgvector_semantic_search_returns_scalar_distance(
    db_session,
    admin_user,
    project,
    monkeypatch,
):
    """真实 pgvector 距离必须是标量；这里防止 `<=>` 被误解析成列表。"""
    document = LibraryDocument(
        title="语义检索资料",
        project_id=project.id,
        dept_id=admin_user.dept_id,
        category="requirement",
        status="active",
        uploader_id=admin_user.id,
    )
    db_session.add(document)
    db_session.flush()
    version = LibraryVersion(
        document_id=document.id,
        version_no=1,
        original_filename="semantic.md",
        storage_key=document_original_key(1, 1, ".md"),
        extension=".md",
        size=10,
        sha256="a" * 64,
        status="ready",
        preview_status="ready",
        ocr_status="not_needed",
        index_status="semantic",
    )
    db_session.add(version)
    db_session.flush()
    embedding = [1.0] + [0.0] * 511
    db_session.add(
        LibraryChunk(
            version_id=version.id,
            seq=0,
            content="权限校验失败时应保留原始错误码。",
            embedding=embedding,
            embedding_model=library_policy.EMBEDDING_MODEL,
        )
    )
    document.current_version_id = version.id
    db_session.commit()
    monkeypatch.setattr(library_embeddings, "embed_query", lambda _text: embedding)

    hits = library_search.search_documents(db_session, "错误码无法匹配关键词", limit=5)

    assert len(hits) == 1
    assert hits[0].match_type == "semantic"
    assert hits[0].document.id == document.id
    assert isinstance(hits[0].score, float)


def test_semantic_search_drops_unrelated_nearest_vectors(
    client,
    auth_headers,
    db_session,
    admin_user,
    project,
    monkeypatch,
):
    """向量最近邻不等于命中；无关问题不能把资料当原文线索返回。"""
    document = LibraryDocument(
        title="语义检索资料",
        project_id=project.id,
        dept_id=admin_user.dept_id,
        category="requirement",
        status="active",
        uploader_id=admin_user.id,
    )
    db_session.add(document)
    db_session.flush()
    version = LibraryVersion(
        document_id=document.id,
        version_no=1,
        original_filename="semantic.md",
        storage_key=document_original_key(1, 1, ".md"),
        extension=".md",
        size=10,
        sha256="b" * 64,
        status="ready",
        preview_status="ready",
        ocr_status="not_needed",
        index_status="semantic",
    )
    db_session.add(version)
    db_session.flush()
    db_session.add(
        LibraryChunk(
            version_id=version.id,
            seq=0,
            content="权限校验失败时应保留原始错误码。",
            embedding=[1.0] + [0.0] * 511,
            embedding_model=library_policy.EMBEDDING_MODEL,
        )
    )
    document.current_version_id = version.id
    db_session.commit()

    unrelated_query = [0.0, 1.0] + [0.0] * 510
    monkeypatch.setattr(library_embeddings, "embed_query", lambda _text: unrelated_query)

    hits = library_search.search_documents(db_session, "你大爷", limit=5)
    assert hits == []

    ask = client.post(
        "/api/v1/ai/ask",
        json={"question": "你大爷", "use_llm": False},
        headers=auth_headers,
    )
    assert ask.status_code == 200, ask.text
    assert ask.json()["document_total"] == 0
    assert ask.json()["documents"] == []


def test_search_merges_duplicate_files_by_sha256(db_session, admin_user, project):
    """同一文件被重复上传成两份资料时，只能作为一条证据返回。"""
    shared_digest = "c" * 64
    documents = []
    for index in range(2):
        document = LibraryDocument(
            title=f"接口规范副本 {index + 1}",
            project_id=project.id,
            dept_id=admin_user.dept_id,
            category="requirement",
            status="active",
            uploader_id=admin_user.id,
        )
        db_session.add(document)
        db_session.flush()
        version = LibraryVersion(
            document_id=document.id,
            version_no=1,
            original_filename="接口规范.md",
            storage_key=document_original_key(document.id, 1, ".md"),
            extension=".md",
            size=20,
            sha256=shared_digest,
            status="ready",
            preview_status="ready",
            ocr_status="not_needed",
            index_status="lexical",
        )
        db_session.add(version)
        db_session.flush()
        db_session.add(
            LibraryChunk(
                version_id=version.id,
                seq=0,
                content="# 权限校验\n\n接口调用失败时保留原始错误码。",
            )
        )
        document.current_version_id = version.id
        documents.append(document)
    db_session.commit()

    hits = library_search.search_documents(db_session, "权限校验", limit=5)

    assert len(hits) == 1
    assert hits[0].document.id in {document.id for document in documents}
    assert hits[0].duplicate_count == 1
    assert hits[0].match_type == "keyword"


def test_pdf_ocr_marks_only_low_text_pages(db_session, monkeypatch):
    """验证 PDF OCR 只标记文字量不足的页面。"""
    regular_page = "这是一段可以正常提取的正文，内容已经超过 OCR 判定阈值，不需要再次识别。"
    pages = iter(
        [
            (["", regular_page], "needed"),
            (["扫描页识别出的密级校验要求", regular_page], "not_needed"),
        ]
    )
    monkeypatch.setattr(library_extract, "_load_pdf_reader", lambda: object)
    monkeypatch.setattr(library_extract, "_extract_pdf_pages", lambda _source: next(pages))
    monkeypatch.setattr(library_extract, "_run_ocr", lambda *_args: b"ocr-pdf")
    original_key = document_original_key(1, 1, ".pdf")

    result = library_extract.extract(b"pdf", ".pdf", "mixed.pdf")

    assert result.ocr_status == "done"
    assert result.derived_files == {"searchable.pdf": b"ocr-pdf"}
    assert library_storage.derived_key_if_exists(original_key, "searchable.pdf") is None
    assert any("密级校验" in chunk["content"] and chunk["ocr_used"] for chunk in result.chunks)
    assert all(not chunk["ocr_used"] for chunk in result.chunks if "正常提取" in chunk["content"])


def test_pypdf_reader_pages_are_extracted_without_iteration():
    """pypdf 6 的 PdfReader 不保证可迭代，真实 PDF 必须走 .pages。"""
    from pypdf import PdfWriter

    buffer = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buffer)

    pages, ocr_status = library_extract._extract_pdf_pages(buffer.getvalue())

    assert pages == [""]
    assert ocr_status == "needed"


def test_docx_embedded_image_ocr_is_indexed(monkeypatch):
    """验证 Word 内嵌图片的 OCR 结果会进入索引。"""
    from docx import Document

    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQd1PeAAAAFElEQVR4nGP8z8DAwMDAxMDAwMAAAA0AAf8B9KcAAAAASUVORK5CYII="
    )
    document = Document()
    paragraph = document.add_paragraph("正文说明")
    paragraph.add_run().add_picture(io.BytesIO(png))
    buffer = io.BytesIO()
    document.save(buffer)
    monkeypatch.setattr(library_extract, "_convert_bytes", lambda *_args: None)
    monkeypatch.setattr(
        library_extract,
        "_ocr_image_bytes",
        lambda _content, _filename: ("截图识别：密级校验失败时保留原文", None),
    )

    result = library_extract.extract(buffer.getvalue(), ".docx", "fixture.docx")

    assert result.ocr_status == "done"
    assert "密级校验失败时保留原文" in result.text
    assert any(chunk["ocr_used"] and "密级校验" in chunk["content"] for chunk in result.chunks)


def test_unknown_ocr_engine_degrades_to_readable_warning(monkeypatch):
    """验证未知 OCR 引擎会降级为可读提示。"""
    monkeypatch.setattr(library_ocr.library_policy, "OCR_ENGINE", "missing-engine")

    with pytest.raises(library_ocr.OcrError, match="不支持的 OCR 引擎"):
        library_ocr.get_engine()
    text, warning = library_extract._ocr_image_bytes(b"image", "screenshot.png")

    assert text is None
    assert warning is not None
    assert "不支持的 OCR 引擎" in warning


def test_worker_heartbeat_renews_lease_only_for_owner(db_session, monkeypatch):
    """验证 Worker 心跳只会为任务持有者续租。"""
    monkeypatch.setattr(library_jobs.library_policy, "WORKER_LEASE_SECONDS", 600)
    job = LibraryJob(
        kind="ingest",
        status="running",
        attempts=1,
        locked_by="worker-a",
        lease_until=utcnow() + timedelta(seconds=60),
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    original_lease = job.lease_until

    assert library_jobs._renew_lease(db_session, job.id, "worker-a", 1) is True
    db_session.refresh(job)
    assert job.lease_until is not None
    assert job.lease_until > original_lease
    assert library_jobs._renew_lease(db_session, job.id, "worker-a", 2) is False
    assert library_jobs._renew_lease(db_session, job.id, "worker-b", 1) is False


def _scope_user(db, admin, name="reader", dept_id=None):
    """创建具有完整菜单权限和本人数据范围的测试成员。"""
    role = Role(role_name=name, role_key=name, data_scope="5", status="0")
    role.menus = list(admin.roles[0].menus)
    actor = User(username=name, display_name=name, hashed_password="unused", dept_id=dept_id or admin.dept_id)
    actor.roles = [role]
    db.add(actor)
    db.commit()
    return actor


@pytest.mark.parametrize("is_exact", [False, True])
def test_upload_cannot_match_hidden_documents(
    client,
    auth_headers,
    admin_user,
    db_session,
    is_exact,
):
    """同部门的范围外资料既不能被自动合并，也不能作为重复上传候选。"""
    content = "# 接口规范\n\n## 登录\n\n用户输入账号密码后登录系统。\n\n## 查询\n\n支持按编号查询档案。\n".encode()
    first = _upload(client, auth_headers, content, "接口规范.md")
    hidden_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    actor = _scope_user(db_session, admin_user)
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}
    assert client.get(f"{DOCUMENTS_API}/{hidden_id}", headers=headers).status_code == 404
    changed = content if is_exact else content.replace("按编号查询".encode(), "按编号和名称查询".encode())
    second = _upload(client, headers, changed, "接口规范-v2.md")
    draft = _draft(client, headers, second["id"])
    assert draft["status"] == "resolved"
    assert draft["resolved_document_id"] != hidden_id
    assert draft["candidate_document_id"] is None
    assert _document(client, auth_headers, hidden_id)["version_count"] == 1


@pytest.mark.parametrize("revocation", ["disabled", "permission", "scope"])
def test_queued_upload_rechecks_current_access(
    client,
    auth_headers,
    admin_user,
    db_session,
    monkeypatch,
    revocation,
):
    """排队后的账号停用、菜单撤销和数据范围收紧都会阻止正式落盘。"""
    actor = _scope_user(db_session, admin_user)
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}
    monkeypatch.setattr(settings, "library_inline_processing", False)
    draft = _upload(client, headers, b"# queued document", "queued.md")
    if revocation == "disabled":
        actor.is_active = False
    elif revocation == "permission":
        actor.roles[0].menus = []
    else:
        actor.roles[0].data_scope = "2"
        actor.roles[0].depts = []
    db_session.commit()
    with pytest.raises(HTTPException):
        upload_service.process_upload(db_session, draft["id"])
    db_session.expire_all()
    assert db_session.get(LibraryDraft, draft["id"]).status == "failed"
    assert not list(db_session.execute(select(LibraryDocument)).scalars())


def test_upload_reloads_scope_after_long_extraction(
    client, admin_user, db_session, monkeypatch,
):
    """提取期间其他会话收紧角色部门范围，归档前必须读取新权限。"""
    actor = _scope_user(db_session, admin_user)
    role = actor.roles[0]
    role.data_scope = '2'
    role.depts = [db_session.get(Dept, admin_user.dept_id)]
    db_session.commit()
    monkeypatch.setattr(settings, 'library_inline_processing', False)
    headers = {'Authorization': f'Bearer {create_access_token(actor.id, actor.token_version)}'}
    draft = _upload(client, headers, b'# long extraction', 'long.md')
    original_extract = library_extract.extract

    def revoke_during_extract(*args):
        """模拟转换时管理员在另一请求中撤销部门授权。"""
        with Session(db_session.get_bind()) as other:
            other.get(Role, role.id).depts = []
            other.commit()
        return original_extract(*args)

    monkeypatch.setattr(library_extract, 'extract', revoke_during_extract)
    with pytest.raises(HTTPException) as error:
        upload_service.process_upload(db_session, draft['id'])
    assert error.value.status_code == 404
    assert not list(db_session.execute(select(LibraryDocument)).scalars())


@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_split_files_survive_source_merge(client, auth_headers, db_session, monkeypatch, cleanup_fails):
    """拆分迁移原件和派生文件，原资料后续归并不会破坏新资料。"""
    first = _upload(client, auth_headers, b"# First version\n\nOriginal.", "source.md")
    source_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    response = client.post(
        f"{DOCUMENTS_API}/{source_id}/versions",
        files={"file": ("source-v2.md", b"# Second version\n\nUpdated.")},
        headers=auth_headers,
    )
    assert response.status_code == 202
    before = _document(client, auth_headers, source_id)
    moved_id = before["current_version_id"]
    previous_id = next(version["id"] for version in before["versions"] if version["id"] != moved_id)
    version = db_session.get(LibraryVersion, moved_id)
    old_key = version.storage_key
    prefix = str(Path(old_key).parent)
    version.preview_key = f"{prefix}/derived/preview.pdf"
    version.searchable_pdf_key = f"{prefix}/derived/searchable.pdf"
    version.sheet_preview_key = f"{prefix}/derived/preview.xlsx"
    for key in (version.preview_key, version.searchable_pdf_key, version.sheet_preview_key):
        get_storage().write_bytes(key, b"derived")
    db_session.commit()
    cleanup = library_storage.delete_unused_version
    if cleanup_fails:
        monkeypatch.setattr(library_storage, "delete_unused_version", lambda *args: None)
    result = client.post(f"{DOCUMENTS_API}/{source_id}/versions/{moved_id}/split", headers=auth_headers)
    monkeypatch.setattr(library_storage, "delete_unused_version", cleanup)
    assert result.status_code == 200, result.text
    split_id = result.json()["id"]
    db_session.expire_all()
    moved = db_session.get(LibraryVersion, moved_id)
    assert moved.storage_key == document_original_key(split_id, 1, ".md")
    assert get_storage().read_bytes(moved.preview_key) == b"derived"
    assert get_storage().read_bytes(moved.searchable_pdf_key) == b"derived"
    assert get_storage().read_bytes(moved.sheet_preview_key) == b"derived"
    assert _document(client, auth_headers, source_id)["current_version_id"] == previous_id
    assert get_storage().exists(old_key) is cleanup_fails
    replacement = client.post(
        f"{DOCUMENTS_API}/{source_id}/versions",
        files={"file": ("replacement.md", b"# Replacement\n\nFresh bytes.")},
        headers=auth_headers,
    )
    assert replacement.status_code == 202
    replacement_id = _document(client, auth_headers, source_id)["current_version_id"]
    assert (
        client.get(f"/api/v1/library/versions/{replacement_id}/download", headers=auth_headers).content
        == b"# Replacement\n\nFresh bytes."
    )
    third = _upload(client, auth_headers, b"# Financial report\n\nBalance: one hundred.", "target.md")
    target_id = _draft(client, auth_headers, third["id"])["resolved_document_id"]
    merged = client.post(f"{DOCUMENTS_API}/{source_id}/merge-into/{target_id}", headers=auth_headers)
    assert merged.status_code == 200, merged.text
    assert _document(client, auth_headers, split_id)["current_version_id"] == moved_id
    download = client.get(f"/api/v1/library/versions/{moved_id}/download", headers=auth_headers)
    assert download.status_code == 200
    assert download.content == b"# Second version\n\nUpdated."


def test_image_import_failure_rolls_back_all_rows(client, auth_headers, db_session):
    """带图片的整批导入失败时，记录、工时、附件和日志均不能部分提交。"""
    png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aS9sAAAAASUVORK5CYII="
    content = (
        '# 导入核对\n\n## 2026-11-19\n\n- [ ] 修复登录问题【1天】\n  登录失败需要修复。\n'
        f'  ![像素](data:image/png;base64,{png})\n'
    )
    first = _upload(client, auth_headers, content.encode(), "导入核对.md")
    doc_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    version_id = _document(client, auth_headers, doc_id)["current_version_id"]
    task = _create_import_task(client, auth_headers, version_id)
    task = _import_task(client, auth_headers, task["id"])
    image = next(image for entry in task["draft"]["entries"] for image in entry["images"])
    result = _commit_import_task(
        client,
        auth_headers,
        task["id"],
        [
            {"title": "整批应回滚", "days": 1, "work_date": "2026-11-19", "image_keys": [image["key"]]},
            {"title": "无效标签", "tag_ids": [999999]},
        ],
    )
    assert result.status_code == 400, result.text
    db_session.expire_all()
    assert not list(db_session.execute(select(Item)).unique().scalars())
    assert not list(db_session.execute(select(Worklog)).scalars())
    assert db_session.get(LibraryImportTask, task["id"]).status == "failed"
    assert not list(settings.storage_dir.glob("ledger/**/*.*"))


def test_reprocess_publishes_files_only_for_current_attempt(db_session, admin_user, monkeypatch):
    """同一 Worker 重新领取后，已经失去租约的旧尝试不能覆盖预览。"""
    _, version = _stored_document(db_session, admin_user)
    queued = version_service.enqueue_reprocess(db_session, version, admin_user)
    job = library_jobs.claim_job(db_session, "worker-a")
    assert job is not None and job.id == queued.id
    job_id = job.id
    filename = library_extract.PDF_PREVIEW_FILENAME
    preview_key = library_storage.derived_key(version.storage_key, filename)
    get_storage().write_bytes(preview_key, b"existing preview")

    def reclaimed_extract(*_args):
        with Session(db_session.get_bind()) as other:
            other.get(LibraryJob, job_id).lease_until = utcnow() - timedelta(seconds=1)
            other.commit()
            replacement = library_jobs.claim_job(other, "worker-a")
            assert replacement is not None and replacement.attempts == 2
        return library_extract.ExtractionResult(text="old", derived_files={filename: b"old attempt"})

    monkeypatch.setattr(library_extract, "extract", reclaimed_extract)
    library_jobs.run_job(db_session, job)
    assert get_storage().read_bytes(preview_key) == b"existing preview"
    db_session.expire_all()
    assert job.status == "running" and version.status == "ready"

    monkeypatch.setattr(
        library_extract,
        "extract",
        lambda *_args: library_extract.ExtractionResult(text="new", derived_files={filename: b"new attempt"}),
    )
    library_jobs.run_job(db_session, job)
    assert job.status == "done" and version.status == "ready"
    assert version.preview_key != preview_key
    assert get_storage().read_bytes(version.preview_key) == b"new attempt"
    assert get_storage().read_bytes(preview_key) == b"existing preview"


def test_malformed_import_job_does_not_interrupt_recovery(db_session):
    """无效目标会结束任务，不会打断过期扫描或 Worker 循环。"""
    job = LibraryJob(
        kind="import_parse",
        payload={"task_id": "invalid"},
        status="running",
        attempts=1,
        max_attempts=2,
        locked_by="worker-a",
        lease_until=utcnow() - timedelta(seconds=1),
    )
    db_session.add(job)
    db_session.commit()
    claimed = library_jobs.claim_job(db_session, "worker-b")
    assert claimed is not None and claimed.id == job.id and claimed.attempts == 2
    library_jobs.run_job(db_session, claimed)
    assert claimed.status == "failed"
    assert "缺少目标" in claimed.last_error


@pytest.mark.parametrize("kind", ["ingest", "reprocess", "import_parse"])
def test_expired_final_attempt_fails_job_and_target(
    client,
    auth_headers,
    db_session,
    monkeypatch,
    kind,
):
    """最后一次尝试租约到期后结束任务和处理中的业务对象。"""
    first = _upload(client, auth_headers, b"# Lease test", "lease.md")
    draft = db_session.get(LibraryDraft, first["id"])
    version = db_session.get(LibraryVersion, draft.resolved_version_id)
    task = _create_import_task(client, auth_headers, version.id)
    target = (
        draft if kind == "ingest" else version if kind == "reprocess" else db_session.get(LibraryImportTask, task["id"])
    )
    target.status = "parsing" if kind == "import_parse" else "processing"
    job = LibraryJob(
        kind=kind,
        status="running",
        attempts=3,
        max_attempts=3,
        locked_by="dead-worker",
        lease_until=utcnow() - timedelta(hours=1),
        draft_id=draft.id if kind == "ingest" else None,
        version_id=version.id if kind == "reprocess" else None,
        payload={"task_id": task["id"]} if kind == "import_parse" else None,
    )
    db_session.add(job)
    db_session.commit()
    assert library_jobs.claim_job(db_session, "replacement") is None
    db_session.refresh(job)
    db_session.refresh(target)
    assert job.status == target.status == "failed"
    assert job.finished_at and job.last_error
    assert job.locked_by is job.lease_until is None


def test_preface_is_searchable(client, auth_headers, db_session, admin_user):
    """首个 Markdown 标题之前的正文也参与索引和检索。"""
    first = _upload(client, auth_headers, "机密前言说明\n\n# 正文标题\n\n正文内容。".encode(), "preface.md")
    doc_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    results = library_search.search_documents(
        db_session, '机密前言', data_scope=resolve_data_scope(db_session, admin_user),
    )
    assert results[0].document.id == doc_id
    assert results[0].match_type == 'keyword'


def test_excel_blank_rows_preserve_search_locator(client, auth_headers, db_session):
    """Excel 空行不会改变后续命中内容的实际行号。"""
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.active.append(["标题"])
    workbook.active.append([None])
    workbook.active.append(["空行后的唯一关键字"])
    content = io.BytesIO()
    workbook.save(content)
    workbook.close()
    first = _upload(client, auth_headers, content.getvalue(), "rows.xlsx")
    doc_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    detail = _document(client, auth_headers, doc_id)
    version_id = detail["current_version_id"]
    hit = db_session.execute(select(LibraryChunk).where(LibraryChunk.version_id == version_id)).scalar_one()
    assert hit.row_to == 3
    assert "第 3 行：空行后的唯一关键字" in hit.content
    assert hit.locator["row_to"] == 3


def test_split_only_version_clears_source_pointer(db_session, admin_user):
    """拆出唯一版本后原资料不再指向已迁走的版本。"""
    document, version = _stored_document(db_session, admin_user)
    source_id = document.id
    result = version_service.split_version(db_session, document, version, admin_user)
    db_session.expire_all()
    source = document_service.get_document(db_session, source_id)
    assert source.current_version_id is None
    assert source.version_count == 0
    assert get_storage().exists(db_session.get(LibraryVersion, version.id).storage_key)
    assert result.current_version_id == version.id


def test_failed_split_preserves_original_and_removes_copy(
    db_session,
    admin_user,
    monkeypatch,
):
    """复制派生文件中途失败会回滚元数据并清理新资料目录。"""
    document, version = _stored_document(db_session, admin_user)
    source_id, version_id, old_key = document.id, version.id, version.storage_key
    original_copy = library_storage.copy_version_to_document
    allocated = []

    def fail_after_copy(version, document_id, version_no):
        """模拟复制后续步骤的失败。"""
        allocated.append(document_id)
        original_copy(version, document_id, version_no)
        raise OSError("模拟复制失败")

    monkeypatch.setattr(library_storage, "copy_version_to_document", fail_after_copy)
    with pytest.raises(OSError):
        version_service.split_version(db_session, document, version, admin_user)
    db_session.expire_all()
    assert db_session.get(LibraryVersion, version_id).document_id == source_id
    assert db_session.get(LibraryDocument, source_id).current_version_id == version_id
    assert get_storage().exists(old_key)
    assert db_session.get(LibraryDocument, allocated[0]) is None
    assert not get_storage().exists(document_original_key(allocated[0], 1, ".md"))


def _stored_document(db, owner, title="接口规范", content=b"# API\n\nSome stable specification.", *, extension=".md"):
    """创建带原件和索引的测试资料。"""
    doc = LibraryDocument(title=title, dept_id=owner.dept_id, uploader_id=owner.id, category="other")
    db.add(doc)
    db.flush()
    key = document_original_key(doc.id, 1, extension)
    get_storage().write_bytes(key, content)
    version = LibraryVersion(
        document_id=doc.id,
        version_no=1,
        original_filename=f"{title}{extension}",
        storage_key=key,
        extension=extension,
        sha256=hashlib.sha256(content).hexdigest(),
        status="ready",
        uploaded_by=owner.id,
    )
    db.add(version)
    db.flush()
    db.add(LibraryChunk(version_id=version.id, seq=0, content=content.decode()))
    doc.current_version_id = version.id
    db.commit()
    db.expire_all()
    return document_service.get_document(db, doc.id), db.get(LibraryVersion, version.id)


def test_links_hide_inaccessible_endpoints(db_session, admin_user, client):
    """关联列表不泄漏任一端范围外的资料或台账。"""
    actor = _scope_user(db_session, admin_user)
    other_dept = Dept(dept_name="范围外部门", ancestors="0")
    db_session.add(other_dept)
    db_session.flush()
    outsider = _scope_user(db_session, admin_user, "outside", other_dept.id)
    hidden_doc, hidden_ver = _stored_document(db_session, outsider, "范围外保密资料")
    visible_item = item_service.create_item(db_session, ItemCreate(title="可见记录"), actor)
    link = LibraryItemLink(
        document_id=hidden_doc.id,
        version_id=hidden_ver.id,
        item_id=visible_item.id,
        relation_type="evidence",
        quote="范围外保密引用原文",
    )
    db_session.add(link)
    own_doc, own_ver = _stored_document(db_session, actor, "自己的资料")
    hidden_item = item_service.create_item(db_session, ItemCreate(title="范围外保密记录"), outsider)
    db_session.add(
        LibraryItemLink(document_id=own_doc.id, version_id=own_ver.id, item_id=hidden_item.id, relation_type="source")
    )
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}
    denied = client.get(f"/api/v1/library/documents/{hidden_doc.id}", headers=headers)
    first = client.get(f"/api/v1/library/items/{visible_item.id}/links", headers=headers)
    second = client.get(f"/api/v1/library/documents/{own_doc.id}/links", headers=headers)
    assert denied.status_code == 404
    assert first.status_code == second.status_code == 200
    assert first.json() == []
    assert second.json() == []
    assert (
        client.get(
            f"/api/v1/library/items/{visible_item.id}/links",
            headers={"Authorization": f"Bearer {create_access_token(admin_user.id, admin_user.token_version)}"},
        ).json()[0]["quote"]
        == "范围外保密引用原文"
    )


def test_uploads_union_department_and_self(db_session, admin_user):
    """上传列表按部门和本人范围取并集。"""
    actor = _scope_user(db_session, admin_user)
    for owner in (actor, admin_user):
        db_session.add(
            LibraryDraft(
                batch_id="batch",
                dept_id=admin_user.dept_id,
                uploader_id=owner.id,
                filename="test.md",
                storage_key="stage/test.md",
                extension=".md",
                sha256="a" * 64,
                title="待确认",
                status="needs_confirmation",
            )
        )
    db_session.commit()
    scope = DataScope(dept_ids=frozenset({admin_user.dept_id}), user_id=actor.id, include_self=True)
    result = upload_service.list_uploads(db_session, data_scope=scope)
    assert len(result) == 2


def test_upload_candidate_hidden_after_scope_change(client, auth_headers, admin_user, db_session):
    """权限收紧后，草稿仍可见但不能再暴露范围外候选资料摘要。"""
    content = b"# Confidential alpha specification"
    first = _upload(client, auth_headers, content, "confidential.md", title="保密资料标题")
    hidden_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    actor = _scope_user(db_session, admin_user)
    actor.roles[0].data_scope = "3"
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}

    second = _upload(client, headers, content, "same.md")
    assert _draft(client, headers, second["id"])["status"] == "duplicate"

    actor.roles[0].data_scope = "5"
    db_session.commit()
    assert client.get(f"{DOCUMENTS_API}/{hidden_id}", headers=headers).status_code == 404
    draft = _draft(client, headers, second["id"])
    assert draft["candidate_document_id"] is None
    assert draft["candidate_document"] is None
    assert draft["match_reason"] is None


@pytest.mark.parametrize("operation", ["merge", "split"])
def test_import_task_source_follows_moved_version(
    client,
    auth_headers,
    db_session,
    operation,
):
    """资料归并或拆分后，待核对任务仍能按新归属继续确认。"""
    first = _upload(
        client,
        auth_headers,
        "## 2026-11-20\n\n- [ ] 修复登录问题【1天】\n".encode(),
        "source.md",
    )
    source_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    version_id = _document(client, auth_headers, source_id)["current_version_id"]
    task = _create_import_task(client, auth_headers, version_id)
    assert _import_task(client, auth_headers, task["id"])["status"] == "awaiting_confirmation"

    if operation == "merge":
        second = _upload(client, auth_headers, b"# Independent financial report\n\nBalance.", "target.md")
        target_id = _draft(client, auth_headers, second["id"])["resolved_document_id"]
        result = client.post(f"{DOCUMENTS_API}/{source_id}/merge-into/{target_id}", headers=auth_headers)
        expected_document_id = target_id
    else:
        result = client.post(
            f"{DOCUMENTS_API}/{source_id}/versions/{version_id}/split",
            headers=auth_headers,
        )
        expected_document_id = result.json()["id"]
    assert result.status_code == 200, result.text

    db_session.expire_all()
    assert db_session.get(LibraryImportTask, task["id"]).document_id == expected_document_id
    committed = _commit_import_task(
        client,
        auth_headers,
        task["id"],
        [{"title": "移动后仍可导入"}],
    )
    assert committed.status_code == 200, committed.text


def test_split_noncurrent_version_keeps_selected_current(client, auth_headers):
    """拆分非当前版本不能改写用户手工选择的当前版本。"""
    first = _upload(client, auth_headers, b"# Version one", "versions.md")
    document_id = _draft(client, auth_headers, first["id"])["resolved_document_id"]
    version_ids = [_document(client, auth_headers, document_id)["current_version_id"]]
    for content in (b"# Version two", b"# Version three"):
        response = client.post(
            f"{DOCUMENTS_API}/{document_id}/versions",
            files={"file": ("versions.md", content)},
            headers=auth_headers,
        )
        assert response.status_code == 202, response.text
        version_ids.append(_document(client, auth_headers, document_id)["current_version_id"])

    selected = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions/{version_ids[0]}/set-current",
        headers=auth_headers,
    )
    assert selected.status_code == 200, selected.text
    split = client.post(
        f"{DOCUMENTS_API}/{document_id}/versions/{version_ids[1]}/split",
        headers=auth_headers,
    )
    assert split.status_code == 200, split.text
    assert _document(client, auth_headers, document_id)["current_version_id"] == version_ids[0]


def test_maximum_document_title_can_split(db_session, admin_user):
    """最长合法标题拆分后仍不超过数据库上限。"""
    document, version = _stored_document(db_session, admin_user)
    document.title = "资" * 255
    db_session.commit()
    split = version_service.split_version(db_session, document, version, admin_user)
    assert len(split.title) <= 255
    assert split.title.endswith("（拆分）")


def test_shared_image_task_can_be_confirmed_by_scoped_user(client, auth_headers, admin_user, db_session):
    """同部门协作者确认任务时，图片批次按任务原始归属校验。"""
    actor = _scope_user(db_session, admin_user)
    actor.roles[0].data_scope = "3"
    db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(actor.id, actor.token_version)}"}
    png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aS9sAAAAASUVORK5CYII="
    content = f"## 2026-11-20\n\n- [ ] 修复问题【1天】\n  ![图](data:image/png;base64,{png})\n"
    draft = _upload(client, auth_headers, content.encode(), "image.md")
    document_id = _draft(client, auth_headers, draft["id"])["resolved_document_id"]
    version_id = _document(client, auth_headers, document_id)["current_version_id"]
    task = _create_import_task(client, auth_headers, version_id)
    shared = _import_task(client, headers, task["id"])
    image = next(image for entry in shared["draft"]["entries"] for image in entry["images"])

    committed = _commit_import_task(
        client,
        headers,
        task["id"],
        [{"title": "协作确认", "image_keys": [image["key"]]}],
    )
    assert committed.status_code == 200, committed.text
    assert committed.json()["attachments"] == 1


def test_reprocess_reuses_active_job_and_keeps_old_index_on_failure(db_session, admin_user, monkeypatch):
    """排队期间复用任务，处理失败保留可搜索的原有内容。"""
    _, version = _stored_document(db_session, admin_user)
    version_id, actor_id = version.id, admin_user.id
    version.index_status = "lexical"
    db_session.commit()
    job = version_service.enqueue_reprocess(db_session, version, admin_user)
    with Session(db_session.get_bind()) as other:
        active = version_service.enqueue_reprocess(
            other, other.get(LibraryVersion, version_id), other.get(User, actor_id)
        )
        assert active.id == job.id
    assert version.status == "ready" and version.index_status == "lexical"
    old_chunk = db_session.scalar(select(LibraryChunk).where(LibraryChunk.version_id == version_id)).content

    def failed_extract(*_args):
        raise RuntimeError("模拟转换失败")

    monkeypatch.setattr(library_extract, "extract", failed_extract)
    claimed = library_jobs.claim_inline_job(db_session, job.id)
    assert claimed is not None
    library_jobs.run_job(db_session, claimed, retry=False)
    db_session.refresh(version)
    assert job.status == "failed"
    assert version.status == "ready" and version.index_status == "lexical"
    assert db_session.scalar(select(LibraryChunk).where(LibraryChunk.version_id == version_id)).content == old_chunk
    assert version_service.enqueue_reprocess(db_session, version, admin_user).id != job.id


@pytest.mark.parametrize("failure", ["write", "commit", "confirmation", "ocr"])
def test_reprocess_publishes_preview_and_index_atomically(db_session, admin_user, monkeypatch, failure):
    """写入或提交失败保留原有结果，提交回执丢失保留已生效的产物。"""
    _, version = _stored_document(db_session, admin_user, content=b"old index", extension=".pdf")
    version.preview_key = library_storage.derived_key(version.storage_key, "preview.pdf")
    version.searchable_pdf_key = library_storage.derived_key(version.storage_key, "searchable.pdf")
    original_preview, original_search = version.preview_key, version.searchable_pdf_key
    for key in (original_preview, original_search):
        get_storage().write_bytes(key, b"old preview")
    version.preview_status = "ready"
    version.ocr_status = "done"
    version.index_status = "lexical"
    db_session.commit()
    queued = version_service.enqueue_reprocess(db_session, version, admin_user)
    claimed = library_jobs.claim_inline_job(db_session, queued.id)
    assert claimed is not None

    result = library_extract.ExtractionResult(
        text="new index",
        chunks=[{"content": "new index", "page": 1}],
        derived_files={"preview.pdf": b"new preview", "searchable.pdf": b"new searchable"},
        ocr_status="failed" if failure == "ocr" else "done",
    )
    monkeypatch.setattr(library_extract, "extract", lambda *_args: result)
    staged = []
    if failure == "write":
        storage = get_storage()
        write_bytes = type(storage).write_bytes

        def write_once(self, key, content):
            staged.append(key)
            if len(staged) == 2:
                raise OSError("模拟第二次对象写入失败")
            write_bytes(self, key, content)

        monkeypatch.setattr(type(storage), "write_bytes", write_once)
    elif failure in {"commit", "confirmation"}:
        commit = db_session.commit

        def fail_first_commit():
            monkeypatch.setattr(db_session, "commit", commit)
            if failure == "confirmation":
                commit()
            raise OSError("模拟提交确认中断")

        monkeypatch.setattr(db_session, "commit", fail_first_commit)

    job_id, version_id = claimed.id, version.id
    library_jobs.run_job(db_session, claimed, retry=False)
    with Session(db_session.get_bind()) as other:
        job = other.get(LibraryJob, job_id)
        current = other.get(LibraryVersion, version_id)
        chunk = other.scalar(select(LibraryChunk).where(LibraryChunk.version_id == version_id))
        assert current.status == "ready" and current.index_status == "lexical"
        assert current.ocr_status == "done"
        if failure == "confirmation":
            assert job.status == "done"
            assert current.searchable_pdf_key != original_search
            assert get_storage().read_bytes(current.searchable_pdf_key) == b"new searchable"
            assert chunk.content == "new index"
        else:
            assert job.status == "failed"
            assert current.preview_key == original_preview and current.searchable_pdf_key == original_search
            assert chunk.content == "old index"
    assert get_storage().read_bytes(original_preview) == get_storage().read_bytes(original_search) == b"old preview"
    if failure == "write":
        assert len(staged) == 2 and all(not get_storage().exists(key) for key in staged)


@pytest.mark.parametrize("move", ["split", "merge"])
@pytest.mark.parametrize("extension", [".pdf", ".xls"])
def test_reprocess_follows_version_moved_during_extract(db_session, admin_user, monkeypatch, move, extension):
    """独立 PostgreSQL 会话可在处理期间迁移版本，发布和后续搬迁均使用同一批结果。"""
    original = b"processing original"
    source, version = _stored_document(db_session, admin_user, "来源", content=original, extension=extension)
    target, _ = _stored_document(db_session, admin_user, "目标")
    source_id, target_id, version_id, actor_id = source.id, target.id, version.id, admin_user.id
    old_key = version.storage_key
    queued = version_service.enqueue_reprocess(db_session, version, admin_user)
    claimed = library_jobs.claim_inline_job(db_session, queued.id)
    assert claimed is not None
    destinations = []
    expected = "重处理索引与预览正文"

    def convert(snapshot, *_args):
        assert snapshot == original
        with Session(db_session.get_bind(), autoflush=False, expire_on_commit=False) as other:
            other.execute(text("SET LOCAL lock_timeout = '2s'"))
            actor = other.get(User, actor_id)
            source_doc = document_service.get_document(other, source_id)
            if move == "split":
                destination = version_service.split_version(
                    other, source_doc, other.get(LibraryVersion, version_id), actor
                )
            else:
                target_doc = document_service.get_document(other, target_id)
                destination = document_service.merge_document_into(other, source_doc, target_doc, actor, None)
            destinations.append(destination.id)
        assert not get_storage().exists(old_key)
        if extension == ".pdf":
            return b"new OCR PDF"
        from openpyxl import Workbook

        workbook = Workbook()
        workbook.active.append([expected])
        buffer = io.BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    if extension == ".pdf":
        monkeypatch.setattr(library_extract, "_run_ocr", convert)
        monkeypatch.setattr(
            library_extract,
            "_extract_pdf_pages",
            lambda source: ([""], "needed") if source == original else ([expected], "not_needed"),
        )
    else:
        monkeypatch.setattr(library_extract, "_convert_bytes", convert)

    library_jobs.run_job(db_session, claimed, retry=False)
    assert claimed.status == "done", claimed.last_error
    db_session.refresh(version)
    assert version.document_id == destinations[0]
    assert get_storage().read_bytes(version.storage_key) == original
    chunk = db_session.scalar(select(LibraryChunk).where(LibraryChunk.version_id == version_id))
    assert expected in chunk.content

    def assert_preview(current):
        key = current.searchable_pdf_key if extension == ".pdf" else current.sheet_preview_key
        assert key.startswith(f"{Path(current.storage_key).parent}/derived/")
        if extension == ".pdf":
            assert get_storage().read_bytes(key) == b"new OCR PDF"
        else:
            assert library_extract.sheet_preview(current)[0]["rows"] == [[expected]]

    assert_preview(version)
    # 再次搬迁已发布的随机路径，确认搬迁逻辑会跟随显式预览引用。
    with Session(db_session.get_bind(), autoflush=False, expire_on_commit=False) as other:
        current_doc = document_service.get_document(other, version.document_id)
        version_service.split_version(
            other, current_doc, other.get(LibraryVersion, version_id), other.get(User, actor_id)
        )
    db_session.refresh(version)
    assert_preview(version)


def test_markdown_preview_preserves_images_past_text_limit(client, auth_headers):
    """长 Markdown 中跨过纯文本截断点的内嵌图和后续正文仍可预览。"""
    image = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aCioAAAAASUVORK5CYII="
    )
    padding = "段" * (library_policy.PREVIEW_TEXT_LIMIT - 60)
    markdown = f"# 长资料\n\n{padding}\n\n![验证图片]({image})\n\n末尾内容。\n"
    assert markdown.index(image) < library_policy.PREVIEW_TEXT_LIMIT < markdown.index(image) + len(image)
    draft = _upload(client, auth_headers, markdown.encode(), "长资料.md", content_type="text/markdown")
    resolved = _draft(client, auth_headers, draft["id"])
    assert resolved["status"] == "resolved", resolved["error"]
    preview = client.get(f"{DOCUMENTS_API}/{resolved['resolved_document_id']}/preview", headers=auth_headers)
    assert preview.status_code == 200
    assert preview.json()["text"] == markdown
    assert preview.json()["warning"] is None
