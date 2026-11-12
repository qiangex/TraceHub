"""资料库与台账记录的关联接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status

from app.api.v1.library.shared import LIBRARY_READ_MENUS, LIBRARY_WRITE_MENUS
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_LIBRARY_LINK_ADD, PERM_LIBRARY_LINK_REMOVE
from app.models import LibraryItemLink, User
from app.schemas.common import Message
from app.schemas.library import LibraryLinkCreate, LibraryLinkOut
from app.services.library import document as document_service
from app.services.library import link as link_service

router = APIRouter(prefix="/library", tags=["资料库"])


@router.get("/items/{item_id}/links", response_model=list[LibraryLinkOut], summary="记录的依据资料")
def list_item_library_links(
    item_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
) -> list[LibraryLinkOut]:
    """记录的依据资料。"""
    return [
        LibraryLinkOut.model_validate(link)
        for link in link_service.list_item_links(db, item_id, resolve_data_scope(db, user))
    ]


@router.get(
    "/documents/{document_id}/links",
    response_model=list[LibraryLinkOut],
    summary="引用资料的台账记录",
)
def list_library_document_links(
    document_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*LIBRARY_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="允许查看回收站资料")] = False,
) -> list[LibraryLinkOut]:
    """引用资料的台账记录。"""
    return [
        LibraryLinkOut.model_validate(link)
        for link in link_service.list_document_links(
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
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_LINK_ADD, *LIBRARY_WRITE_MENUS))],
) -> LibraryLinkOut:
    """关联记录。"""
    data_scope = resolve_data_scope(db, actor)
    document = document_service.get_document(db, document_id, data_scope)
    return LibraryLinkOut.model_validate(
        link_service.add_link(db, document, payload, actor, data_scope)
    )


@router.delete("/links/{link_id}", response_model=Message, summary="解除资料关联")
def delete_library_link(
    link_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_LIBRARY_LINK_REMOVE, *LIBRARY_WRITE_MENUS))],
) -> Message:
    """解除资料关联。"""
    link = db.get(LibraryItemLink, link_id)
    if link is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="资料关联不存在")
    document_service.get_document(db, link.document_id, resolve_data_scope(db, actor))
    link_service.delete_link(db, link, actor)
    return Message(detail="已解除关联")
