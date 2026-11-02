"""资料库接口：上传、版本、预览、记录关联和导入台账。"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi import status as http_status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access
from app.db.session import session_engine
from app.models import LibraryItemLink, User
from app.schemas.common import Message, Page
from app.schemas.document import DocumentCommitResult
from app.schemas.library import (
    LibraryDocumentBrief,
    LibraryDocumentDetail,
    LibraryDocumentUpdate,
    LibraryImportCommitRequest,
    LibraryImportParseOut,
    LibraryLinkCreate,
    LibraryLinkOut,
    LibraryPreviewOut,
    LibraryUploadDraftOut,
    LibraryUploadResolveRequest,
    LibraryUploadResult,
    LibraryVersionCandidateOut,
    LibraryVersionOut,
)
from app.services import library_service, library_storage
from app.workers.library_inline import run_library_job

router = APIRouter(prefix="/library", tags=["资料库"])

LIBRARY_READ_MENUS = (
    "records_library",
    "records_ledger",
    "records_search",
    "records_board",
    "inbox",
    "summary_worklogs",
)
LIBRARY_WRITE_MENUS = ("records_library", "records_ledger", "records_board", "inbox")
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.post(
    "/uploads",
    response_model=LibraryUploadResult,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="上传资料到暂存区",
)
def upload_library_file(
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
    file: Annotated[UploadFile, File(description="待归档资料")],
    project_id: Annotated[int | None, Form(description="所属项目")] = None,
    category: Annotated[str, Form(description="资料类型")] = "other",
    title: Annotated[str | None, Form(description="资料标题，默认取文件名")] = None,
    batch_id: Annotated[str | None, Form(description="批量上传批次")] = None,
    version_note: Annotated[str | None, Form(description="版本说明")] = None,
    target_document_id: Annotated[int | None, Form(description="直接作为指定资料的新版本")] = None,
) -> LibraryUploadResult:
    content = _read_upload(file)
    draft, job = library_service.upload_draft(
        db,
        actor,
        filename=file.filename or "document",
        content=content,
        content_type=file.content_type,
        project_id=project_id,
        category=category,
        title=title,
        batch_id=batch_id,
        version_note=version_note,
        target_document_id=target_document_id,
        data_scope=resolve_data_scope(db, actor),
    )
    if settings.library_inline_processing:
        background_tasks.add_task(run_library_job, job.id, session_engine(db))
    return LibraryUploadResult(draft=LibraryUploadDraftOut.model_validate(draft))


@router.get("/uploads", response_model=list[LibraryUploadDraftOut], summary="上传暂存列表")
def list_library_uploads(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    batch_id: Annotated[str | None, Query(description="上传批次")] = None,
    pending_only: Annotated[bool, Query(description="只看未完成或待确认")] = False,
) -> list[LibraryUploadDraftOut]:
    return [
        LibraryUploadDraftOut.model_validate(draft)
        for draft in library_service.list_uploads(
            db,
            data_scope=resolve_data_scope(db, user),
            batch_id=batch_id,
            pending_only=pending_only,
        )
    ]


@router.get("/uploads/{draft_id}", response_model=LibraryUploadDraftOut, summary="上传处理状态")
def get_library_upload(
    draft_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> LibraryUploadDraftOut:
    return LibraryUploadDraftOut.model_validate(
        library_service.get_upload(db, draft_id, resolve_data_scope(db, user))
    )


@router.post("/uploads/{draft_id}/resolve", response_model=LibraryDocumentBrief | None, summary="确认版本归并")
def resolve_library_upload(
    draft_id: int,
    payload: LibraryUploadResolveRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentBrief | None:
    draft = library_service.get_upload(db, draft_id, resolve_data_scope(db, actor))
    document = library_service.resolve_upload(db, draft, payload, actor)
    return LibraryDocumentBrief.model_validate(document) if document else None


@router.get("/documents", response_model=Page[LibraryDocumentBrief], summary="资料列表")
def list_library_documents(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    project_id: Annotated[int | None, Query(description="项目 ID")] = None,
    category: Annotated[str | None, Query(description="资料类型")] = None,
    keyword: Annotated[str | None, Query(max_length=200, description="标题或文件名关键词")] = None,
    deleted: Annotated[bool, Query(description="只看回收站")] = False,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> Page[LibraryDocumentBrief]:
    rows, total = library_service.list_documents(
        db,
        data_scope=resolve_data_scope(db, user),
        page=page,
        page_size=page_size,
        project_id=project_id,
        category=category,
        keyword=keyword,
        deleted=deleted,
    )
    return Page(
        items=[LibraryDocumentBrief.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/documents/{document_id}", response_model=LibraryDocumentDetail, summary="资料详情")
def get_library_document(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="允许查看回收站资料")] = False,
) -> LibraryDocumentDetail:
    document = library_service.get_document(
        db,
        document_id,
        resolve_data_scope(db, user),
        include_deleted=include_deleted,
    )
    return LibraryDocumentDetail.model_validate(document)


@router.patch("/documents/{document_id}", response_model=LibraryDocumentDetail, summary="更新资料信息")
def update_library_document(
    document_id: int,
    payload: LibraryDocumentUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        library_service.update_document(db, document, payload, actor, data_scope)
    )


@router.delete("/documents/{document_id}", response_model=Message, summary="资料移入回收站")
def recycle_library_document(
    document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> Message:
    document = library_service.get_document(db, document_id, resolve_data_scope(db, actor))
    library_service.move_document_to_recycle(db, document, actor)
    return Message(detail="已移入回收站")


@router.post("/documents/{document_id}/restore", response_model=LibraryDocumentDetail, summary="恢复资料")
def restore_library_document(
    document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    document = library_service.get_document(
        db,
        document_id,
        resolve_data_scope(db, actor),
        include_deleted=True,
    )
    return LibraryDocumentDetail.model_validate(library_service.restore_document(db, document, actor))


@router.post(
    "/documents/{document_id}/versions",
    response_model=LibraryUploadResult,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="上传资料新版本",
)
def upload_library_version(
    document_id: int,
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
    file: Annotated[UploadFile, File(description="新版本文件")],
    version_note: Annotated[str | None, Form(description="版本说明")] = None,
    batch_id: Annotated[str | None, Form(description="批量上传批次")] = None,
) -> LibraryUploadResult:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    draft, job = library_service.upload_draft(
        db,
        actor,
        filename=file.filename or "document",
        content=_read_upload(file),
        content_type=file.content_type,
        project_id=document.project_id,
        category=document.category,
        title=document.title,
        batch_id=batch_id,
        version_note=version_note,
        target_document_id=document.id,
        data_scope=data_scope,
    )
    if settings.library_inline_processing:
        background_tasks.add_task(run_library_job, job.id, session_engine(db))
    return LibraryUploadResult(draft=LibraryUploadDraftOut.model_validate(draft))


@router.get(
    "/documents/{document_id}/versions",
    response_model=list[LibraryVersionOut],
    summary="资料版本历史",
)
def list_library_versions(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> list[LibraryVersionOut]:
    document = library_service.get_document(db, document_id, resolve_data_scope(db, user))
    return [LibraryVersionOut.model_validate(version) for version in document.versions]


@router.get(
    "/documents/{document_id}/version-candidates",
    response_model=list[LibraryVersionCandidateOut],
    summary="扫描疑似同资料的历史版本",
)
def list_library_version_candidates(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> list[LibraryVersionCandidateOut]:
    data_scope = resolve_data_scope(db, user)
    document = library_service.get_document(db, document_id, data_scope)
    return [
        LibraryVersionCandidateOut(
            document=LibraryDocumentBrief.model_validate(candidate.document),
            score=candidate.score,
            content_score=candidate.content_score,
            name_score=candidate.name_score,
            structure_score=candidate.structure_score,
            reason=candidate.reason,
        )
        for candidate in library_service.find_version_candidates(db, document, data_scope)
    ]


@router.post(
    "/documents/{document_id}/merge-into/{target_document_id}",
    response_model=LibraryDocumentDetail,
    summary="把误拆的资料并入另一份资料",
)
def merge_library_document(
    document_id: int,
    target_document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    data_scope = resolve_data_scope(db, actor)
    source = library_service.get_document(db, document_id, data_scope)
    target = library_service.get_document(db, target_document_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        library_service.merge_document_into(db, source, target, actor, data_scope)
    )


@router.post(
    "/documents/{document_id}/versions/{version_id}/set-current",
    response_model=LibraryDocumentDetail,
    summary="设为当前版本",
)
def set_library_current_version(
    document_id: int,
    version_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    version = library_service.get_version(db, version_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        library_service.set_current_version(db, document, version, actor)
    )


@router.post(
    "/documents/{document_id}/versions/{version_id}/reprocess",
    response_model=Message,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="重新处理版本",
)
def reprocess_library_version(
    document_id: int,
    version_id: int,
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> Message:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    version = library_service.get_version(db, version_id, data_scope)
    if version.document_id != document.id:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="版本不属于这份资料")
    job = library_service.enqueue_reprocess(db, version, actor)
    if settings.library_inline_processing:
        background_tasks.add_task(run_library_job, job.id, session_engine(db))
    return Message(detail="已重新加入处理队列")


@router.post(
    "/documents/{document_id}/versions/{version_id}/split",
    response_model=LibraryDocumentDetail,
    summary="把版本拆分为独立资料",
)
def split_library_version(
    document_id: int,
    version_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    version = library_service.get_version(db, version_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        library_service.split_version(db, document, version, actor)
    )


@router.get("/documents/{document_id}/preview", response_model=LibraryPreviewOut, summary="资料预览")
def preview_library_document(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    version_id: Annotated[int | None, Query(description="指定版本，默认当前版本")] = None,
) -> LibraryPreviewOut:
    document = library_service.get_document(db, document_id, resolve_data_scope(db, user))
    return library_service.preview_document(db, document, version_id)


@router.get("/versions/{version_id}/preview-file", summary="读取资料预览文件")
def get_library_preview_file(
    version_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> FileResponse:
    version = library_service.get_version(db, version_id, resolve_data_scope(db, user))
    path = library_storage.preview_file_path(version)
    if path is None and version.extension == ".pdf":
        path = library_storage.path_of(version.storage_key)
    if path is None or not path.exists():
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="预览文件尚未生成")
    return FileResponse(path, media_type="application/pdf", filename=f"{Path(version.original_filename).stem}.pdf")


@router.get("/versions/{version_id}/download", summary="下载资料原文件")
def download_library_version(
    version_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> FileResponse:
    version = library_service.get_version(db, version_id, resolve_data_scope(db, user))
    path = library_storage.path_of(version.storage_key)
    if not path.exists():
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="资料文件已丢失")
    return FileResponse(
        path,
        media_type=version.content_type or "application/octet-stream",
        filename=version.original_filename,
    )


@router.post(
    "/documents/{document_id}/imports/parse",
    response_model=LibraryImportParseOut,
    summary="从资料解析台账草稿",
)
def parse_library_import(
    document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
    version_id: Annotated[int | None, Query(description="指定版本")] = None,
    mode: Annotated[str, Query(pattern="^(auto|rule|ai)$", description="解析模式")] = "auto",
) -> LibraryImportParseOut:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    parse = library_service.parse_import(
        db,
        document,
        version_id=version_id,
        mode=mode,
        actor=actor,
        data_scope=data_scope,
    )
    version = library_service.get_version(db, version_id, data_scope) if version_id else document.current_version
    if version is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="资料还没有可导入版本")
    return LibraryImportParseOut(document_id=document.id, version_id=version.id, parse=parse)


@router.post(
    "/documents/{document_id}/imports/commit",
    response_model=DocumentCommitResult,
    summary="确认从资料导入台账",
)
def commit_library_import(
    document_id: int,
    payload: LibraryImportCommitRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> DocumentCommitResult:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    result = library_service.commit_import(db, document, payload, actor, data_scope)
    return DocumentCommitResult.model_validate(result)


@router.get("/items/{item_id}/links", response_model=list[LibraryLinkOut], summary="记录的依据资料")
def list_item_library_links(
    item_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> list[LibraryLinkOut]:
    return [
        LibraryLinkOut.model_validate(link)
        for link in library_service.list_item_links(db, item_id, resolve_data_scope(db, user))
    ]


@router.get(
    "/documents/{document_id}/links",
    response_model=list[LibraryLinkOut],
    summary="引用资料的台账记录",
)
def list_document_library_links(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="允许查看回收站资料")] = False,
) -> list[LibraryLinkOut]:
    return [
        LibraryLinkOut.model_validate(link)
        for link in library_service.list_document_links(
            db,
            document_id,
            resolve_data_scope(db, user),
            include_deleted=include_deleted,
        )
    ]


@router.post(
    "/documents/{document_id}/links",
    response_model=LibraryLinkOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="关联记录",
)
def create_library_link(
    document_id: int,
    payload: LibraryLinkCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> LibraryLinkOut:
    data_scope = resolve_data_scope(db, actor)
    document = library_service.get_document(db, document_id, data_scope)
    return LibraryLinkOut.model_validate(
        library_service.add_link(db, document, payload, actor, data_scope)
    )


@router.delete("/links/{link_id}", response_model=Message, summary="解除资料关联")
def delete_library_link(
    link_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*LIBRARY_WRITE_MENUS))],
) -> Message:
    link = db.get(LibraryItemLink, link_id)
    if link is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="资料关联不存在")
    library_service.get_document(db, link.document_id, resolve_data_scope(db, actor))
    library_service.delete_link(db, link, actor)
    return Message(detail="已解除关联")


def _read_upload(file: UploadFile) -> bytes:
    """在进入业务层前限制读取量，避免超大请求先把 API 内存打满。"""
    limit = settings.max_upload_mb * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while chunk := file.file.read(min(1024 * 1024, limit - total + 1)):
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=http_status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"文件超过 {settings.max_upload_mb}MB 限制",
            )
        chunks.append(chunk)
    return b"".join(chunks)
