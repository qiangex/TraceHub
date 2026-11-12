"""标签管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_SYSTEM_TAG_ADD, PERM_SYSTEM_TAG_EDIT, PERM_SYSTEM_TAG_REMOVE
from app.models import User
from app.schemas.ledger.tag import TagCreate, TagOut, TagUpdate
from app.services.ledger import tag as tag_service

router = APIRouter(prefix="/ledger/tags", tags=["标签"])

TAG_READ_MENUS = (
    "inbox",
    "ledger_projects",
    "ledger_items",
    "search",
    "ledger_board",
    "summary_reports",
    "summary_worklogs",
    "sys_tag",
)


@router.get("", response_model=list[TagOut], summary="标签列表")
def list_tags(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access(*TAG_READ_MENUS))],
) -> list[TagOut]:
    """标签列表。"""
    return [TagOut.model_validate(tag) for tag in tag_service.list_tags(db)]


@router.post("", response_model=TagOut, status_code=status.HTTP_201_CREATED, summary="新建标签")
def create_tag(
    payload: TagCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_TAG_ADD, "sys_tag"))],
) -> TagOut:
    """新建标签。"""
    return TagOut.model_validate(tag_service.create_tag(db, payload))


@router.patch("/{tag_id}", response_model=TagOut, summary="更新标签")
def update_tag(
    tag_id: int,
    payload: TagUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_TAG_EDIT, "sys_tag"))],
) -> TagOut:
    """更新标签。"""
    tag = tag_service.get_tag(db, tag_id)
    return TagOut.model_validate(tag_service.update_tag(db, tag, payload))


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除标签")
def delete_tag(
    tag_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_TAG_REMOVE, "sys_tag"))],
) -> None:
    """删除标签。"""
    tag_service.delete_tag(db, tag_service.get_tag(db, tag_id))
