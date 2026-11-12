"""资料库文档接口：列表、详情、回收站、归并与预览。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.library.shared import LIBRARY_READ_MENUS, LIBRARY_WRITE_MENUS, PageParam, PageSizeParam
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_LIBRARY_EDIT, PERM_LIBRARY_REMOVE
from app.models import User
from app.schemas.common import Message, Page
from app.schemas.library import (
    LibraryDocumentBrief,
    LibraryDocumentDetail,
    LibraryDocumentUpdate,
    LibraryPreviewOut,
)
from app.services.library import document as document_service
from app.services.library import preview as preview_service

router = APIRouter(prefix="/library", tags=["资料库"])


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
    """资料列表。"""
    rows, total = document_service.list_documents(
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
    """资料详情。"""
    document = document_service.get_document(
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
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    """更新资料信息。"""
    data_scope = resolve_data_scope(db, actor)
    document = document_service.get_document(db, document_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        document_service.update_document(db, document, payload, actor, data_scope)
    )


@router.delete("/documents/{document_id}", response_model=Message, summary="资料移入回收站")
def delete_library_document(
    document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_REMOVE, *LIBRARY_WRITE_MENUS))],
) -> Message:
    """资料移入回收站。"""
    document = document_service.get_document(db, document_id, resolve_data_scope(db, actor))
    document_service.move_document_to_recycle(db, document, actor)
    return Message(detail="已移入回收站")


@router.post("/documents/{document_id}/restore", response_model=LibraryDocumentDetail, summary="恢复资料")
def restore_library_document(
    document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    """恢复资料。"""
    document = document_service.get_document(
        db,
        document_id,
        resolve_data_scope(db, actor),
        include_deleted=True,
    )
    return LibraryDocumentDetail.model_validate(document_service.restore_document(db, document, actor))


@router.post(
    "/documents/{document_id}/merge-into/{target_document_id}",
    response_model=LibraryDocumentDetail,
    summary="把误拆的资料并入另一份资料",
)
def merge_library_document(
    document_id: int,
    target_document_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_EDIT, *LIBRARY_WRITE_MENUS))],
) -> LibraryDocumentDetail:
    """把误拆的资料并入另一份资料。"""
    data_scope = resolve_data_scope(db, actor)
    source = document_service.get_document(db, document_id, data_scope)
    target = document_service.get_document(db, target_document_id, data_scope)
    return LibraryDocumentDetail.model_validate(
        document_service.merge_document_into(db, source, target, actor, data_scope)
    )


@router.get("/documents/{document_id}/preview", response_model=LibraryPreviewOut, summary="资料预览")
def get_library_document_preview(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    version_id: Annotated[int | None, Query(description="指定版本，默认当前版本")] = None,
) -> LibraryPreviewOut:
    """资料预览。"""
    document = document_service.get_document(db, document_id, resolve_data_scope(db, user))
    return preview_service.preview_document(db, document, version_id)
