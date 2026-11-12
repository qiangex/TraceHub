"""资料库上传接口。"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile
from fastapi import status as http_status

from app.api.v1.library.shared import LIBRARY_READ_MENUS, LIBRARY_WRITE_MENUS, read_upload
from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_LIBRARY_EDIT, PERM_LIBRARY_UPLOAD
from app.db.session import session_engine
from app.models import User
from app.schemas.library import (
    LibraryDocumentBrief,
    LibraryUploadDraftOut,
    LibraryUploadResolveRequest,
    LibraryUploadResult,
)
from app.services.library import upload as upload_service
from app.workers.library.inline import run_library_job

router = APIRouter(prefix="/library", tags=["资料库"])


@router.post(
    "/uploads",
    response_model=LibraryUploadResult,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="上传资料到暂存区",
)
def upload_library_file(
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_UPLOAD, *LIBRARY_WRITE_MENUS))],
    file: Annotated[UploadFile, File(description="待归档资料")],
    project_id: Annotated[int | None, Form(description="所属项目")] = None,
    category: Annotated[str, Form(description="资料类型")] = "other",
    title: Annotated[str | None, Form(description="资料标题，默认取文件名")] = None,
    batch_id: Annotated[str | None, Form(description="批量上传批次")] = None,
    version_note: Annotated[str | None, Form(description="版本说明")] = None,
    target_document_id: Annotated[int | None, Form(description="直接作为指定资料的新版本")] = None,
) -> LibraryUploadResult:
    """上传资料到暂存区。"""
    content = read_upload(file)
    draft, job = upload_service.upload_draft(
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
    """上传暂存列表。"""
    return [
        LibraryUploadDraftOut.model_validate(draft)
        for draft in upload_service.list_uploads(
            db,
            data_scope=resolve_data_scope(db, user),
            batch_id=batch_id,
            pending_only=pending_only,
        )
    ]


@router.post("/uploads/{draft_id}/resolve", response_model=LibraryDocumentBrief | None, summary="确认版本归并")
def resolve_library_upload(
    draft_id: int,
    payload: LibraryUploadResolveRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentBrief | None:
    """确认版本归并。"""
    data_scope = resolve_data_scope(db, actor)
    draft = upload_service.get_upload(db, draft_id, data_scope)
    document = upload_service.resolve_upload(db, draft, payload, actor, data_scope)
    return LibraryDocumentBrief.model_validate(document) if document else None
