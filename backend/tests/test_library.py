"""资料库：上传、版本、预览、记录依据与检索。"""

import base64
import io
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core import library_policy
from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.security import hash_password
from app.core.storage import document_original_key, document_prefix, get_storage
from app.models import (
    Dept,
    LibraryChunk,
    LibraryDocument,
    LibraryDraft,
    LibraryEvent,
    LibraryJob,
    LibraryVersion,
    Menu,
    Role,
    User,
)
from app.schemas.library import LibraryUploadResolveRequest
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
    assert list(get_storage().iter_objects("library/staging")) == []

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


def test_archived_project_cannot_accept_new_version_for_existing_document(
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


def test_library_reader_can_open_only_linked_record_without_record_writes(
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


def test_legacy_xls_uses_worker_cached_workbook_for_preview_and_import(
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


def test_import_creates_record_and_evidence_stays_on_original_version(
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


def test_near_identical_filename_with_large_edit_requires_confirmation(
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


def test_existing_date_suffixed_documents_can_be_detected_and_merged(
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


def test_high_total_score_with_low_content_similarity_never_auto_merges(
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


def test_resolve_upload_cannot_merge_into_document_outside_data_scope(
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
        storage_key="library/staging/merge.md",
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


def test_similarity_candidates_are_limited_to_the_same_department(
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
    searchable_key = library_storage.derived_key(original_key, "searchable.pdf")
    monkeypatch.setattr(library_storage, "write_derived_file", lambda *_args: searchable_key)

    result = library_extract._pdf_document(original_key, b"pdf", "mixed.pdf")

    assert result.ocr_status == "done"
    assert result.searchable_pdf_key == searchable_key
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
    monkeypatch.setattr(library_extract, "_convert_storage_file", lambda *_args: None)
    monkeypatch.setattr(
        library_extract,
        "_ocr_image_bytes",
        lambda _content, _filename: ("截图识别：密级校验失败时保留原文", None),
    )

    result = library_extract._docx_document("1/v1/original.docx", buffer.getvalue())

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
        lease_until=None,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    original_lease = job.lease_until

    assert library_jobs._renew_lease(db_session, job.id, "worker-a") is True
    db_session.refresh(job)
    assert job.lease_until is not None
    assert original_lease is None or job.lease_until > original_lease
    assert library_jobs._renew_lease(db_session, job.id, "worker-b") is False
