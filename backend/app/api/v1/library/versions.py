"""资料库版本接口：历史、归并、重处理、拆分与文件读取。"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi import status as http_status
from fastapi.responses import StreamingResponse

from app.api.v1.library.shared import LIBRARY_READ_MENUS, LIBRARY_WRITE_MENUS, read_upload
from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_LIBRARY_EDIT, PERM_LIBRARY_UPLOAD
from app.core.storage import content_disposition, get_storage
from app.db.session import session_engine
from app.models import User
from app.schemas.common import Message
from app.schemas.library import (
    LibraryDocumentBrief,
    LibraryDocumentDetail,
    LibraryUploadDraftOut,
    LibraryUploadResult,
    LibraryVersionCandidateOut,
    LibraryVersionOut,
)
from app.services.library import document as document_service
from app.services.library import storage as library_storage
from app.services.library import upload as upload_service
from app.services.library import version as version_service
from app.workers.library.inline import run_library_job

router = APIRouter(prefix="/library", tags=["资料库"])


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
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_UPLOAD, *LIBRARY_WRITE_MENUS))],
    file: Annotated[UploadFile, File(description="新版本文件")],
    version_note: Annotated[str | None, Form(description="版本说明")] = None,
    batch_id: Annotated[str | None, Form(description="批量上传批次")] = None,
) -> LibraryUploadResult:
    """上传资料新版本。"""
    data_scope = resolve_data_scope(db, actor)
    document = document_service.get_document(db, document_id, data_scope)
    draft, job = upload_service.upload_draft(
        db,
        actor,
        filename=file.filename or "document",
        content=read_upload(file),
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
    """资料版本历史。"""
    document = document_service.get_document(db, document_id, resolve_data_scope(db, user))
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
    """扫描疑似同资料的历史版本。"""
    data_scope = resolve_data_scope(db, user)
    document = document_service.get_document(db, document_id, data_scope)
    return [
        LibraryVersionCandidateOut(
            document=LibraryDocumentBrief.model_validate(candidate.document),
            score=candidate.score,
            content_score=candidate.content_score,
            name_score=candidate.name_score,
            structure_score=candidate.structure_score,
            reason=candidate.reason,
        )
        for candidate in version_service.find_version_candidates(db, document, data_scope)
    ]


@router.post(
    "/documents/{document_id}/versions/{version_id}/set-current",
    response_model=LibraryDocumentDetail,
    summary="设为当前版本",
)
def set_current_library_version(
    document_id: int,
    version_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    """设为当前版本。"""
    data_scope = resolve_data_scope(db, actor)
    document = document_service.get_document(db, document_id, data_scope)
    version = version_service.get_version(db, version_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        version_service.set_current_version(db, document, version, actor)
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
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> Message:
    """重新处理版本。"""
    data_scope = resolve_data_scope(db, actor)
    document = document_service.get_document(db, document_id, data_scope)
    version = version_service.get_version(db, version_id, data_scope)
    if version.document_id != document.id:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="版本不属于这份资料")
    job = version_service.enqueue_reprocess(db, version, actor)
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
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    """把版本拆分为独立资料。"""
    data_scope = resolve_data_scope(db, actor)
    document = document_service.get_document(db, document_id, data_scope)
    version = version_service.get_version(db, version_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        version_service.split_version(db, document, version, actor)
    )


@router.get("/versions/{version_id}/preview-file", summary="读取资料预览文件")
def get_library_preview_file(
    version_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> StreamingResponse:
    """读取资料预览文件。"""
    version = version_service.get_version(db, version_id, resolve_data_scope(db, user))
    storage = get_storage()
    storage_key = library_storage.preview_file_key(version)
    if storage_key is None and version.extension == ".pdf":
        storage_key = version.storage_key if storage.exists(version.storage_key) else None
    if storage_key is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="预览文件尚未生成")
    filename = f"{Path(version.original_filename).stem}.pdf"
    return StreamingResponse(
        storage.iter_bytes(storage_key),
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(filename, inline=True)},
    )


@router.get("/versions/{version_id}/download", summary="下载资料原文件")
def download_library_version(
    version_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> StreamingResponse:
    """下载资料原文件。"""
    version = version_service.get_version(db, version_id, resolve_data_scope(db, user))
    storage = get_storage()
    if not storage.exists(version.storage_key):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="资料文件已丢失")
    return StreamingResponse(
        storage.iter_bytes(version.storage_key),
        media_type=version.content_type or "application/octet-stream",
        headers={"Content-Disposition": content_disposition(version.original_filename)},
    )
