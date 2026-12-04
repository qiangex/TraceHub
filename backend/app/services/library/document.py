"""资料库文档：列表、详情、回收站与归并。"""

from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_library_scope
from app.models import (
    LibraryDocument,
    LibraryDraft,
    LibraryEvent,
    LibraryImportTask,
    LibraryItemLink,
    LibraryVersion,
    User,
)
from app.schemas.library.document import LibraryDocumentUpdate
from app.services.ledger import project as project_service
from app.services.library import storage as library_storage
from app.services.library.event import add_event


def list_documents(
    db: Session,
    *,
    data_scope: DataScope | None,
    page: int = 1,
    page_size: int = 20,
    project_id: int | None = None,
    category: str | None = None,
    keyword: str | None = None,
    deleted: bool = False,
) -> tuple[list[LibraryDocument], int]:
    """分页查询资料。"""
    stmt = apply_library_scope(select(LibraryDocument), data_scope)
    stmt = stmt.where(LibraryDocument.deleted_at.is_not(None) if deleted else LibraryDocument.deleted_at.is_(None))
    if project_id is not None:
        stmt = stmt.where(LibraryDocument.project_id == project_id)
    if category:
        stmt = stmt.where(LibraryDocument.category == category)
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                LibraryDocument.title.ilike(pattern),
                LibraryDocument.description.ilike(pattern),
                LibraryDocument.versions.any(LibraryVersion.original_filename.ilike(pattern)),
            )
        )
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = list(
        db.execute(
            stmt.options(
                selectinload(LibraryDocument.versions),
                selectinload(LibraryDocument.links),
                selectinload(LibraryDocument.current_version),
            )
            .order_by(LibraryDocument.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
    )
    _apply_import_statuses(db, rows)
    return rows, total


def _apply_import_statuses(db: Session, documents: list[LibraryDocument]) -> None:
    """一次查询补齐列表页的导入状态，避免逐条资料查询任务表。"""
    version_ids = [document.current_version_id for document in documents if document.current_version_id]
    statuses: dict[int, str] = {}
    if version_ids:
        rows = db.execute(
            select(LibraryImportTask.version_id, LibraryImportTask.status).where(
                LibraryImportTask.version_id.in_(version_ids)
            )
        ).all()
        completed_versions: set[int] = set()
        importing_versions: set[int] = set()
        for version_id, import_status in rows:
            if version_id is None:
                continue
            if import_status == "completed":
                completed_versions.add(version_id)
            elif import_status in {"queued", "parsing", "awaiting_confirmation", "committing"}:
                importing_versions.add(version_id)
        for version_id in version_ids:
            if version_id in completed_versions:
                statuses[version_id] = "imported"
            elif version_id in importing_versions:
                statuses[version_id] = "importing"

    for document in documents:
        if document.current_version is None:
            document._import_status = "unavailable"
        elif document.current_version.status == "processing":
            document._import_status = "processing"
        elif document.current_version.status != "ready":
            document._import_status = "unavailable"
        else:
            document._import_status = statuses.get(document.current_version_id or 0, "ready")


def get_document(
    db: Session,
    document_id: int,
    data_scope: DataScope | None = None,
    *,
    include_deleted: bool = False,
) -> LibraryDocument:
    """按 ID 读取资料。"""
    stmt = apply_library_scope(
        select(LibraryDocument).where(LibraryDocument.id == document_id),
        data_scope,
    )
    if not include_deleted:
        stmt = stmt.where(LibraryDocument.deleted_at.is_(None))
    document = db.execute(
        stmt.options(
            selectinload(LibraryDocument.versions).selectinload(LibraryVersion.links),
            selectinload(LibraryDocument.links),
            selectinload(LibraryDocument.current_version),
        ).execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料不存在")
    return document


def update_document(
    db: Session,
    document: LibraryDocument,
    payload: LibraryDocumentUpdate,
    actor: User,
    data_scope: DataScope | None,
) -> LibraryDocument:
    """更新资料信息。"""
    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data and data["project_id"] is not None:
        project = project_service.get_project(
            db,
            data["project_id"],
            data_scope=data_scope,
            require_active=True,
        )
        data["dept_id"] = project.dept_id
    for field_name, value in data.items():
        setattr(document, field_name, value)
    add_event(db, document.id, "update", "更新资料信息", actor_id=actor.id)
    db.commit()
    db.refresh(document)
    return document


def move_document_to_recycle(db: Session, document: LibraryDocument, actor: User) -> None:
    """把资料移入回收站。"""
    document.status = "recycling"
    document.deleted_at = datetime.now(UTC).replace(tzinfo=None)
    add_event(db, document.id, "delete", "资料移入回收站", actor_id=actor.id)
    db.commit()


def restore_document(db: Session, document: LibraryDocument, actor: User) -> LibraryDocument:
    """从回收站恢复资料。"""
    document.status = "active"
    document.deleted_at = None
    add_event(db, document.id, "restore", "从回收站恢复资料", actor_id=actor.id)
    db.commit()
    db.refresh(document)
    return document


def merge_document_into(
    db: Session,
    source: LibraryDocument,
    target: LibraryDocument,
    actor: User,
    data_scope: DataScope | None,
) -> LibraryDocument:
    """把误拆的资料整体并入目标资料，保留版本、依据和审计记录。"""
    if source.id == target.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能并入当前资料")
    if source.dept_id != target.dept_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="只能归并同一部门的资料")
    if source.deleted_at is not None or target.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="回收站资料不能归并")

    # 资料主表带 joined eager 关系，锁单独取 id，避免 PostgreSQL 拒绝外连接 FOR UPDATE。
    locked_ids = set(
        db.execute(
            select(LibraryDocument.id)
            .where(LibraryDocument.id.in_([source.id, target.id]))
            .order_by(LibraryDocument.id)
            .with_for_update()
        ).scalars()
    )
    if locked_ids != {source.id, target.id}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料不存在")

    source_versions = list(
        db.execute(
            select(LibraryVersion)
            .where(LibraryVersion.document_id == source.id)
            .order_by(LibraryVersion.created_at, LibraryVersion.version_no)
            .execution_options(populate_existing=True)
        ).scalars()
    )
    target_versions = list(
        db.execute(
            select(LibraryVersion).where(LibraryVersion.document_id == target.id)
        ).scalars()
    )
    if not source_versions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="被归并资料没有版本")

    source_current_id = source.current_version_id
    target_current_id = target.current_version_id
    next_no = max((version.version_no for version in target_versions), default=0) + 1

    source.current_version_id = None
    db.flush()
    for offset, version in enumerate(source_versions):
        library_storage.copy_version_to_document(version, target.id, next_no + offset)
        version.document_id = target.id
        version.version_no = next_no + offset

    db.execute(
        update(LibraryItemLink)
        .where(LibraryItemLink.document_id == source.id)
        .values(document_id=target.id)
    )
    db.execute(
        update(LibraryEvent)
        .where(LibraryEvent.document_id == source.id)
        .values(document_id=target.id)
    )
    db.execute(
        update(LibraryDraft)
        .where(LibraryDraft.resolved_document_id == source.id)
        .values(resolved_document_id=target.id)
    )
    db.execute(
        update(LibraryDraft)
        .where(LibraryDraft.candidate_document_id == source.id)
        .values(candidate_document_id=target.id)
    )
    # 任务保留标题、版本号等历史快照，但实时来源指针必须跟版本一起迁移，
    # 否则待核对任务会因 document_id 置空而无法继续确认。
    db.execute(
        update(LibraryImportTask)
        .where(LibraryImportTask.document_id == source.id)
        .values(document_id=target.id)
    )

    source_current = next((version for version in source_versions if version.id == source_current_id), None)
    target_current = next((version for version in target_versions if version.id == target_current_id), None)
    if target_current is None:
        latest_version = max(source_versions, key=lambda version: (version.created_at, version.version_no))
        target.current_version_id = source_current.id if source_current is not None else latest_version.id
    elif source_current is not None and source_current.created_at > target_current.created_at:
        target.current_version_id = source_current.id

    add_event(
        db,
        target.id,
        "merge_in",
        f"并入「{source.title}」的 {len(source_versions)} 个版本",
        actor_id=actor.id,
        meta={
            "source_document_id": source.id,
            "source_title": source.title,
            "moved_version_ids": [version.id for version in source_versions],
        },
    )
    db.flush()
    db.execute(delete(LibraryDocument).where(LibraryDocument.id == source.id))
    db.commit()
    library_storage.delete_document_files(source.id)
    return get_document(db, target.id, data_scope)
