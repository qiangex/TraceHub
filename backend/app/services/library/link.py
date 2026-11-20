"""资料与台账记录之间的引用关系。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_item_scope, apply_library_scope
from app.models import Item, LibraryDocument, LibraryItemLink, User
from app.schemas.library.link import LibraryLinkCreate
from app.services.ledger import item as item_service
from app.services.library.document import get_document
from app.services.library.version import get_version

RELATION_LABELS = {
    "source": "来源文档",
    "evidence": "依据资料",
    "related": "相关资料",
}


def add_link(
    db: Session,
    document: LibraryDocument,
    payload: LibraryLinkCreate,
    actor: User,
    data_scope: DataScope | None,
) -> LibraryItemLink:
    """建立台账记录与资料的关联。"""
    item = item_service.get_item(db, payload.item_id, data_scope=data_scope)
    version = get_version(db, payload.version_id, data_scope) if payload.version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择这份资料的有效版本")
    existing = db.execute(
        select(LibraryItemLink).where(
            LibraryItemLink.version_id == version.id,
            LibraryItemLink.item_id == item.id,
            LibraryItemLink.relation_type == payload.relation_type,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    link = LibraryItemLink(
        document_id=document.id,
        version_id=version.id,
        item_id=item.id,
        relation_type=payload.relation_type,
        locator=payload.locator,
        quote=payload.quote,
        note=payload.note,
        created_by=actor.id,
    )
    db.add(link)
    item_service.add_log(
        db,
        item,
        f"关联资料「{document.title}」V{version.version_no}（{RELATION_LABELS[payload.relation_type]}）",
        actor,
        kind="system",
        commit=False,
    )
    db.commit()
    db.refresh(link)
    return link


def list_item_links(db: Session, item_id: int, data_scope: DataScope | None) -> list[LibraryItemLink]:
    """列出记录关联的资料。"""
    item_service.get_item(db, item_id, data_scope=data_scope)
    return list(
        db.execute(
            apply_library_scope(
                select(LibraryItemLink)
                .join(LibraryDocument, LibraryDocument.id == LibraryItemLink.document_id)
                .where(LibraryItemLink.item_id == item_id, LibraryDocument.deleted_at.is_(None)),
                data_scope,
            )
            .options(
                selectinload(LibraryItemLink.document),
                selectinload(LibraryItemLink.version),
                selectinload(LibraryItemLink.item),
                selectinload(LibraryItemLink.creator),
            )
            .order_by(LibraryItemLink.created_at.desc())
        ).scalars()
    )


def get_linked_item(db: Session, item_id: int, data_scope: DataScope | None):
    """只允许资料库读者打开确实被可见资料引用的台账记录。"""
    item = item_service.get_item(db, item_id, data_scope=data_scope)
    linked = db.execute(
        apply_library_scope(
            select(LibraryItemLink.id)
            .join(LibraryDocument, LibraryDocument.id == LibraryItemLink.document_id)
            .where(LibraryItemLink.item_id == item_id, LibraryDocument.deleted_at.is_(None)),
            data_scope,
        ).limit(1)
    ).scalar_one_or_none()
    if linked is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")
    return item


def list_document_links(
    db: Session,
    document_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> list[LibraryItemLink]:
    """列出引用这份资料的台账记录，详情页据此提供可追溯入口。"""
    get_document(db, document_id, data_scope, include_deleted=include_deleted)
    return list(
        db.execute(
            apply_item_scope(
                select(LibraryItemLink)
                .join(Item, Item.id == LibraryItemLink.item_id)
                .where(LibraryItemLink.document_id == document_id, Item.deleted_at.is_(None)),
                data_scope,
            )
            .options(
                selectinload(LibraryItemLink.document),
                selectinload(LibraryItemLink.version),
                selectinload(LibraryItemLink.item),
                selectinload(LibraryItemLink.creator),
            )
            .order_by(LibraryItemLink.created_at.desc())
        ).scalars()
    )


def get_link(db: Session, link_id: int, data_scope: DataScope | None) -> LibraryItemLink:
    """读取资料关联并校验所属资料的数据范围。"""
    link = db.get(LibraryItemLink, link_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料关联不存在")
    get_document(db, link.document_id, data_scope)
    item_service.get_item(db, link.item_id, data_scope=data_scope)
    return link


def delete_link(db: Session, link: LibraryItemLink, actor: User) -> None:
    """解除资料关联。"""
    item = db.get(Item, link.item_id)
    if item is not None:
        item_service.add_log(db, item, f"解除资料「{link.document.title}」的关联", actor, kind="system", commit=False)
    db.delete(link)
    db.commit()
