"""资料库业务：上传、版本归并、预览、记录关联和导入台账。"""

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.core import library_policy
from app.core.config import settings
from app.core.data_scope import DataScope, apply_library_scope, assignable_dept_ids, default_business_dept_id
from app.models import (
    Item,
    LibraryChunk,
    LibraryDocument,
    LibraryDraft,
    LibraryEvent,
    LibraryImportTask,
    LibraryItemLink,
    LibraryJob,
    LibraryVersion,
    User,
)
from app.schemas.document import DocumentCommitRequest
from app.schemas.library import (
    LibraryDocumentUpdate,
    LibraryImportCommitRequest,
    LibraryLinkCreate,
    LibraryPreviewOut,
    LibraryUploadResolveRequest,
)
from app.services import (
    attachment_service,
    item_service,
    library_embeddings,
    library_extract,
    library_match,
    library_storage,
    project_service,
)
from app.services.documents import assets, commit_entries, parse_document

RELATION_LABELS = {
    "source": "来源文档",
    "evidence": "依据资料",
    "related": "相关资料",
}
CATEGORIES = {
    "requirement": "需求文档",
    "design": "设计资料",
    "meeting": "会议纪要",
    "acceptance": "验收资料",
    "report": "报告",
    "other": "其他",
}


def upload_draft(
    db: Session,
    actor: User,
    *,
    filename: str,
    content: bytes,
    content_type: str | None,
    project_id: int | None,
    category: str,
    title: str | None,
    batch_id: str | None,
    version_note: str | None,
    target_document_id: int | None,
    data_scope: DataScope | None,
) -> tuple[LibraryDraft, LibraryJob]:
    """保存暂存文件并入队；正式的版本号要等相似度判断后再分配。"""
    extension = Path(filename or "").suffix.lower()
    if extension not in library_policy.SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"暂不支持 {extension or '这种'} 格式",
        )
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件是空的")
    if len(content) / 1024 / 1024 > settings.max_upload_mb:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )

    dept_id = _resolve_dept_id(db, actor, project_id, data_scope)
    if target_document_id is not None:
        target = get_document(db, target_document_id, data_scope)
        if target.project_id is not None:
            project_service.get_project(
                db,
                target.project_id,
                data_scope=data_scope,
                require_active=True,
            )
        dept_id = target.dept_id
        project_id = target.project_id
    safe_filename = Path(filename or "").name or f"document{extension}"
    normalized_title = (title or Path(safe_filename).stem).strip()[:255] or "未命名资料"
    resolved_batch = batch_id or uuid.uuid4().hex
    storage_key = library_storage.save_incoming(resolved_batch, safe_filename, content)
    draft = LibraryDraft(
        batch_id=resolved_batch,
        project_id=project_id,
        dept_id=dept_id,
        uploader_id=actor.id,
        filename=safe_filename,
        storage_key=storage_key,
        content_type=content_type,
        extension=extension,
        size=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        title=normalized_title,
        category=category if category in CATEGORIES else "other",
        version_note=version_note,
        match_reason={"forced_document_id": target_document_id} if target_document_id else None,
        status="processing",
    )
    db.add(draft)
    db.flush()
    job = LibraryJob(kind="ingest", draft_id=draft.id, status="queued")
    db.add(job)
    try:
        db.commit()
    except Exception:
        db.rollback()
        library_storage.discard_staging(storage_key)
        raise
    db.refresh(draft)
    db.refresh(job)
    return draft, job


def enqueue_reprocess(
    db: Session,
    version: LibraryVersion,
    actor: User,
) -> LibraryJob:
    """重新提取、OCR 和建立索引，保留已经确定的资料与版本号。"""
    version.status = "processing"
    version.index_status = "pending"
    db.execute(delete(LibraryChunk).where(LibraryChunk.version_id == version.id))
    job = LibraryJob(
        kind="reprocess",
        version_id=version.id,
        payload={"actor_id": actor.id},
        status="queued",
    )
    db.add(job)
    add_event(db, version.document_id, "reprocess", "重新处理资料版本", actor_id=actor.id, version_id=version.id)
    db.commit()
    db.refresh(job)
    return job


def process_upload(db: Session, draft_id: int) -> LibraryDocument:
    """处理暂存文件，完成转换/OCR/索引后自动归并或进入待确认。"""
    draft = db.get(LibraryDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="上传暂存不存在")
    if draft.status == "resolved":
        if draft.resolved_document_id:
            return _get_document_unscoped(db, draft.resolved_document_id)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="上传已处理")

    try:
        extracted = library_extract.extract(draft.storage_key, draft.extension, draft.filename)
        draft.extracted_text = extracted.text[: library_policy.PREVIEW_TEXT_LIMIT]
        draft.preview_key = extracted.preview_key
        draft.searchable_pdf_key = extracted.searchable_pdf_key
        _embed_chunks(extracted.chunks)
        draft.chunks = extracted.chunks
        draft.error = "\n".join(extracted.warnings) or None

        forced_document_id = (draft.match_reason or {}).get("forced_document_id")
        if forced_document_id:
            target = get_document(db, int(forced_document_id), None)
            if target.project_id is not None:
                project_service.get_project(
                    db,
                    target.project_id,
                    data_scope=None,
                    require_active=True,
                )
            document = _promote_draft(
                db,
                draft,
                extracted,
                document=target,
                match_score=1.0,
                match_reason={"decision": "manual_version", "target_document_id": target.id},
                actor_id=draft.uploader_id,
            )
            return _commit_promoted(db, draft, document)

        duplicate = _find_exact_duplicate(db, draft)
        if duplicate is not None and duplicate.document_id != draft.candidate_document_id:
            draft.status = "duplicate"
            draft.candidate_document_id = duplicate.document_id
            draft.resolved_version_id = duplicate.id
            draft.match_score = 1.0
            draft.match_reason = {"exact_duplicate": True, "candidate_filename": duplicate.original_filename}
            db.commit()
            return duplicate.document

        candidates = library_match.find_candidates(
            db,
            filename=draft.filename,
            text=extracted.text,
            dept_id=draft.dept_id,
            project_id=draft.project_id,
            category=draft.category,
            data_scope=None,
        )
        best = candidates[0] if candidates else None
        if best is not None:
            second_score = candidates[1].score if len(candidates) > 1 else 0.0
            same_context = (
                best.document.project_id == draft.project_id
                and best.document.category == draft.category
            )
            strong_unique = (
                best.score >= library_policy.AUTO_MERGE_SCORE
                and best.content_score >= library_policy.AUTO_MERGE_CONTENT_SCORE
                and best.name_score >= library_policy.AUTO_MERGE_NAME_SCORE
                and same_context
                and best.score - second_score >= 0.04
            )
            if strong_unique:
                document = _promote_draft(
                    db,
                    draft,
                    extracted,
                    document=best.document,
                    match_score=best.score,
                    match_reason={**best.reason, "decision": "auto_merge"},
                    actor_id=draft.uploader_id,
                )
                return _commit_promoted(db, draft, document)
            near_name_version = (
                best.name_score >= library_policy.CONFIRM_NAME_SCORE
                and best.score >= library_policy.CONFIRM_NEAR_SCORE
                and best.content_score >= 0.20
                and same_context
            )
            if best.score >= library_policy.CONFIRM_MERGE_SCORE or near_name_version:
                draft.status = "needs_confirmation"
                draft.candidate_document_id = best.document.id
                draft.match_score = best.score
                draft.match_reason = {**best.reason, "decision": "needs_confirmation"}
                db.commit()
                return _get_document_unscoped(db, best.document.id)

        document = _promote_draft(
            db,
            draft,
            extracted,
            document=None,
            match_score=best.score if best else None,
            match_reason={**(best.reason if best else {}), "decision": "new_document"},
            actor_id=draft.uploader_id,
        )
        return _commit_promoted(db, draft, document)
    except Exception as exc:
        db.rollback()
        failed = db.get(LibraryDraft, draft_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = str(exc)[:2000]
            db.commit()
        raise


def process_version(db: Session, version_id: int) -> LibraryVersion:
    """重新处理已归档版本；版本号和已有记录关联保持不变。"""
    version = db.get(LibraryVersion, version_id)
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料版本不存在")
    try:
        extracted = library_extract.extract(version.storage_key, version.extension, version.original_filename)
        _embed_chunks(extracted.chunks)
        db.execute(delete(LibraryChunk).where(LibraryChunk.version_id == version.id))
        version.preview_key = extracted.preview_key or version.preview_key
        version.searchable_pdf_key = extracted.searchable_pdf_key or version.searchable_pdf_key
        version.preview_status = extracted.preview_status
        version.ocr_status = extracted.ocr_status
        version.index_status = "semantic" if any(chunk.get("embedding") for chunk in extracted.chunks) else "lexical"
        version.status = "ready"
        for index, raw in enumerate(extracted.chunks):
            db.add(
                LibraryChunk(
                    version_id=version.id,
                    seq=index,
                    content=str(raw.get("content") or "")[:100_000],
                    locator=raw.get("locator"),
                    page=raw.get("page"),
                    sheet_name=raw.get("sheet_name"),
                    row_from=raw.get("row_from"),
                    row_to=raw.get("row_to"),
                    ocr_used=bool(raw.get("ocr_used")),
                    embedding_model=library_policy.EMBEDDING_MODEL if raw.get("embedding") else None,
                    embedding=raw.get("embedding"),
                )
            )
        db.commit()
        db.refresh(version)
        return version
    except Exception:
        db.rollback()
        failed = db.get(LibraryVersion, version_id)
        if failed is not None:
            failed.status = "failed"
            failed.index_status = "failed"
            db.commit()
        raise


def resolve_upload(
    db: Session,
    draft: LibraryDraft,
    payload: LibraryUploadResolveRequest,
    actor: User,
    data_scope: DataScope | None = None,
) -> LibraryDocument | None:
    """人工确认版本归并方式；动作只影响当前暂存，不修改历史版本。"""
    if draft.status not in {"needs_confirmation", "duplicate"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="这份上传不需要确认")

    if payload.action == "ignore":
        draft.status = "resolved"
        draft.resolved_at = datetime.now(UTC).replace(tzinfo=None)
        draft.error = "已忽略"
        db.commit()
        library_storage.discard_staging(draft.storage_key)
        return None

    extracted = library_extract.ExtractionResult(
        text=draft.extracted_text or "",
        chunks=draft.chunks or [],
        preview_key=draft.preview_key,
        searchable_pdf_key=draft.searchable_pdf_key,
        sheet_preview_key=library_storage.derived_key_if_exists(
            draft.storage_key,
            library_extract.SHEET_PREVIEW_FILENAME,
        ),
        preview_status="ready" if draft.preview_key else "unavailable",
    )
    if payload.action == "merge":
        target_id = payload.document_id or draft.candidate_document_id
        if target_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择要归入的资料")
        target = get_document(db, target_id, data_scope)
        if target.dept_id != draft.dept_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="只能归并同一部门的资料")
        document = _promote_draft(
            db,
            draft,
            extracted,
            document=target,
            match_score=draft.match_score,
            match_reason={**(draft.match_reason or {}), "decision": "manual_merge"},
            actor_id=actor.id,
        )
        return _commit_promoted(db, draft, document)

    if payload.action == "new_document":
        draft.title = (payload.title or draft.title).strip()[:255] or draft.title
        document = _promote_draft(
            db,
            draft,
            extracted,
            document=None,
            match_score=draft.match_score,
            match_reason={**(draft.match_reason or {}), "decision": "split_to_new_document"},
            actor_id=actor.id,
        )
        return _commit_promoted(db, draft, document)

    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的处理方式")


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
        for version_id, status in rows:
            if version_id is None:
                continue
            if status == "completed":
                completed_versions.add(version_id)
            elif status in {"queued", "parsing", "awaiting_confirmation", "committing"}:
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


def get_version(
    db: Session,
    version_id: int,
    data_scope: DataScope | None = None,
) -> LibraryVersion:
    version = db.execute(
        select(LibraryVersion)
        .join(LibraryDocument, LibraryVersion.document_id == LibraryDocument.id)
        .where(LibraryVersion.id == version_id)
        .options(selectinload(LibraryVersion.links))
    ).scalar_one_or_none()
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料版本不存在")
    get_document(db, version.document_id, data_scope)
    return version


def update_document(
    db: Session,
    document: LibraryDocument,
    payload: LibraryDocumentUpdate,
    actor: User,
    data_scope: DataScope | None,
) -> LibraryDocument:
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
    document.status = "recycling"
    document.deleted_at = datetime.now(UTC).replace(tzinfo=None)
    add_event(db, document.id, "delete", "资料移入回收站", actor_id=actor.id)
    db.commit()


def restore_document(db: Session, document: LibraryDocument, actor: User) -> LibraryDocument:
    document.status = "active"
    document.deleted_at = None
    add_event(db, document.id, "restore", "从回收站恢复资料", actor_id=actor.id)
    db.commit()
    db.refresh(document)
    return document


def set_current_version(
    db: Session,
    document: LibraryDocument,
    version: LibraryVersion,
    actor: User,
) -> LibraryDocument:
    if version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="版本不属于这份资料")
    if version.status != "ready":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="版本尚未处理完成")
    document.current_version_id = version.id
    add_event(
        db,
        document.id,
        "set_current",
        f"将 V{version.version_no} 设为当前版本",
        actor_id=actor.id,
        version_id=version.id,
    )
    db.commit()
    db.refresh(document)
    return document


def split_version(
    db: Session,
    document: LibraryDocument,
    version: LibraryVersion,
    actor: User,
) -> LibraryDocument:
    if version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="版本不属于这份资料")
    new_document = LibraryDocument(
        title=f"{document.title}（拆分）",
        project_id=document.project_id,
        dept_id=document.dept_id,
        category=document.category,
        description=f"由 {document.title} 的 V{version.version_no} 拆分",
        uploader_id=actor.id,
        status="active",
    )
    db.add(new_document)
    db.flush()
    version.document_id = new_document.id
    version.version_no = 1
    db.execute(
        update(LibraryItemLink)
        .where(LibraryItemLink.version_id == version.id)
        .values(document_id=new_document.id)
    )
    new_document.current_version_id = version.id
    _repair_current_version(db, document)
    add_event(db, document.id, "split_out", f"V{version.version_no} 已拆分为独立资料", actor_id=actor.id)
    add_event(db, new_document.id, "split_in", "由资料版本拆分创建", actor_id=actor.id, version_id=version.id)
    db.commit()
    db.refresh(new_document)
    return new_document


def find_version_candidates(
    db: Session,
    document: LibraryDocument,
    data_scope: DataScope | None,
) -> list[library_match.MatchCandidate]:
    """重新扫描已归档资料，供历史数据人工修正版本关系。"""
    version = document.current_version
    if version is None:
        return []

    text = "\n\n".join(
        db.execute(
            select(LibraryChunk.content)
            .where(LibraryChunk.version_id == version.id)
            .order_by(LibraryChunk.seq)
        ).scalars()
    )
    candidates = library_match.find_candidates(
        db,
        filename=version.original_filename,
        text=text,
        dept_id=document.dept_id,
        project_id=document.project_id,
        category=document.category,
        data_scope=data_scope,
        exclude_document_id=document.id,
    )
    return [
        candidate
        for candidate in candidates
        if candidate.score >= library_policy.CONFIRM_NEAR_SCORE
        or candidate.name_score >= library_policy.CONFIRM_NAME_SCORE
    ]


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


def list_uploads(
    db: Session,
    *,
    data_scope: DataScope | None,
    batch_id: str | None = None,
    pending_only: bool = False,
) -> list[LibraryDraft]:
    stmt = select(LibraryDraft).order_by(LibraryDraft.created_at.desc())
    if data_scope is not None and not data_scope.unrestricted:
        conditions = []
        if data_scope.dept_ids:
            conditions.append(LibraryDraft.dept_id.in_(data_scope.dept_ids))
        if data_scope.include_self and data_scope.user_id is not None:
            conditions.append(LibraryDraft.uploader_id == data_scope.user_id)
        stmt = stmt.where(*conditions) if conditions else stmt.where(False)
    if batch_id:
        stmt = stmt.where(LibraryDraft.batch_id == batch_id)
    if pending_only:
        stmt = stmt.where(LibraryDraft.status.in_(["processing", "needs_confirmation", "duplicate"]))
    return list(db.execute(stmt.limit(200)).scalars())


def get_upload(
    db: Session,
    draft_id: int,
    data_scope: DataScope | None,
) -> LibraryDraft:
    draft = db.get(LibraryDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="上传暂存不存在")
    if data_scope is not None and not data_scope.unrestricted:
        if draft.dept_id not in data_scope.dept_ids and not (
            data_scope.include_self and draft.uploader_id == data_scope.user_id
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="上传暂存不存在")
    return draft


def add_link(
    db: Session,
    document: LibraryDocument,
    payload: LibraryLinkCreate,
    actor: User,
    data_scope: DataScope | None,
) -> LibraryItemLink:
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
    )
    db.commit()
    db.refresh(link)
    return link


def list_item_links(db: Session, item_id: int, data_scope: DataScope | None) -> list[LibraryItemLink]:
    item_service.get_item(db, item_id, data_scope=data_scope)
    return list(
        db.execute(
            select(LibraryItemLink)
            .where(LibraryItemLink.item_id == item_id)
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
            .where(LibraryItemLink.item_id == item_id),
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
            select(LibraryItemLink)
            .where(LibraryItemLink.document_id == document_id)
            .options(
                selectinload(LibraryItemLink.document),
                selectinload(LibraryItemLink.version),
                selectinload(LibraryItemLink.item),
                selectinload(LibraryItemLink.creator),
            )
            .order_by(LibraryItemLink.created_at.desc())
        ).scalars()
    )


def delete_link(db: Session, link: LibraryItemLink, actor: User) -> None:
    item = db.get(Item, link.item_id)
    if item is not None:
        item_service.add_log(db, item, f"解除资料「{link.document.title}」的关联", actor, kind="system")
    db.delete(link)
    db.commit()


def preview_document(
    db: Session,
    document: LibraryDocument,
    version_id: int | None = None,
) -> LibraryPreviewOut:
    version = get_version(db, version_id, None) if version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料还没有可预览版本")
    ocr_used = any(chunk.ocr_used for chunk in version.chunks)
    base = settings.api_prefix
    download_url = f"{base}/library/versions/{version.id}/download"
    preview_file_url = f"{base}/library/versions/{version.id}/preview-file"
    raw = library_storage.read_bytes(version.storage_key)
    suffix = version.extension.lower()
    if suffix in {".txt", ".md", ".markdown"}:
        text = _decode_text(raw)
        return LibraryPreviewOut(
            kind="markdown" if suffix in {".md", ".markdown"} else "text",
            filename=version.original_filename,
            content_type=version.content_type,
            text=text[: library_policy.PREVIEW_TEXT_LIMIT],
            download_url=download_url,
            locator_support=["line", "section"],
            ocr_used=ocr_used,
        )
    if suffix in {".xlsx", ".xls"}:
        sheets = library_extract.sheet_preview(version.storage_key, suffix)
        if not sheets:
            text = "\n\n".join(chunk.content for chunk in version.chunks)
            if text:
                return LibraryPreviewOut(
                    kind="text",
                    filename=version.original_filename,
                    content_type="text/plain",
                    text=text[: library_policy.PREVIEW_TEXT_LIMIT],
                    download_url=download_url,
                    locator_support=["sheet", "row"],
                    ocr_used=ocr_used,
                    warning="表格网格暂不可用，当前展示已提取的内容；重新处理版本可恢复网格预览",
                )
        return LibraryPreviewOut(
            kind="sheet",
            filename=version.original_filename,
            content_type=version.content_type,
            sheets=sheets,
            download_url=download_url,
            locator_support=["sheet", "row", "cell"],
            ocr_used=ocr_used,
        )
    if suffix == ".pdf":
        return LibraryPreviewOut(
            kind="pdf",
            filename=version.original_filename,
            content_type="application/pdf",
            file_url=preview_file_url,
            download_url=download_url,
            locator_support=["page"],
            ocr_used=ocr_used,
        )
    if version.preview_key or version.searchable_pdf_key:
        return LibraryPreviewOut(
            kind="pdf",
            filename=version.original_filename,
            content_type="application/pdf",
            file_url=preview_file_url,
            download_url=download_url,
            locator_support=["page", "section"],
            ocr_used=ocr_used,
        )
    text = "\n\n".join(chunk.content for chunk in version.chunks)
    if text:
        return LibraryPreviewOut(
            kind="text",
            filename=version.original_filename,
            content_type="text/plain",
            text=text[: library_policy.PREVIEW_TEXT_LIMIT],
            download_url=download_url,
            locator_support=["section"],
            ocr_used=ocr_used,
            warning="版面预览服务暂不可用，当前展示提取文本",
        )
    return LibraryPreviewOut(
        kind="unavailable",
        filename=version.original_filename,
        content_type=version.content_type,
        download_url=download_url,
        warning="预览产物尚未生成，请稍后重试或下载原文件",
    )


def parse_import(
    db: Session,
    document: LibraryDocument,
    *,
    version_id: int | None,
    mode: str,
    actor: User,
    data_scope: DataScope | None,
):
    """从资料当前版本解析台账草稿；旧格式和 PDF 先转成可解析文本。"""
    version = get_version(db, version_id, data_scope) if version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料还没有可导入版本")
    source = library_storage.read_bytes(version.storage_key)
    filename = version.original_filename
    extension = version.extension.lower()
    if extension in {".pdf", ".doc"}:
        text = "\n\n".join(chunk.content for chunk in version.chunks).strip()
        if not text:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="这份资料还没有可导入的正文")
        source = text.encode("utf-8")
        filename = f"{Path(filename).stem}.md"
        extension = ".md"
    elif extension == ".xls":
        converted = library_extract.sheet_source_bytes(version.storage_key, extension)
        if converted is None:
            text = "\n\n".join(chunk.content for chunk in version.chunks).strip()
            if not text:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="这份资料还没有可导入的正文")
            source = text.encode("utf-8")
            filename = f"{Path(filename).stem}.md"
            extension = ".md"
        else:
            source = converted
            filename = f"{Path(filename).stem}.xlsx"
            extension = ".xlsx"
    if extension not in {".md", ".markdown", ".txt", ".docx", ".xlsx"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="暂时无法从这种格式导入台账")
    return parse_document(
        db,
        filename,
        source,
        document.project_id,
        mode=mode,
        data_scope=data_scope,
        user_id=actor.id,
    )


def commit_import(
    db: Session,
    document: LibraryDocument,
    payload: LibraryImportCommitRequest,
    actor: User,
    data_scope: DataScope | None,
    *,
    import_task_id: int | None = None,
    commit: bool = True,
):
    version = get_version(db, payload.version_id, data_scope) if payload.version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择这份资料的有效版本")
    base_payload = DocumentCommitRequest(
        import_id=payload.import_id,
        project_id=payload.project_id,
        assignee_id=payload.assignee_id,
        create_worklogs=payload.create_worklogs,
        entries=payload.entries,
    )
    result: dict | None = None
    try:
        result = commit_entries(db, base_payload, actor, data_scope=data_scope, commit=False)
        for item_brief in result["items"]:
            existing = db.execute(
                select(LibraryItemLink).where(
                    LibraryItemLink.version_id == version.id,
                    LibraryItemLink.item_id == item_brief.id,
                    LibraryItemLink.relation_type == payload.relation_type,
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(
                    LibraryItemLink(
                        document_id=document.id,
                        version_id=version.id,
                        item_id=item_brief.id,
                        relation_type=payload.relation_type,
                        locator=payload.locator or {"imported_from": version.original_filename},
                        quote=payload.quote,
                        created_by=actor.id,
                    )
                )
        add_event(
            db,
            document.id,
            "import",
            f"从 V{version.version_no} 导入 {result['created']} 条记录",
            actor_id=actor.id,
            version_id=version.id,
            meta={"created": result["created"], "import_task_id": import_task_id},
        )
        if commit:
            db.commit()
        else:
            db.flush()
    except Exception:
        db.rollback()
        if result is not None:
            for storage_key in result.get("_attachment_keys", []):
                attachment_service.delete_attachment_file(storage_key)
            if import_prefix := result.get("_import_prefix"):
                assets.discard_batch(import_prefix)
        raise
    if commit and (import_prefix := result.get("_import_prefix")):
        assets.discard_batch(import_prefix)
    return result


def add_event(
    db: Session,
    document_id: int,
    kind: str,
    message: str,
    *,
    actor_id: int | None = None,
    version_id: int | None = None,
    meta: dict | None = None,
) -> None:
    db.add(
        LibraryEvent(
            document_id=document_id,
            version_id=version_id,
            actor_id=actor_id,
            kind=kind,
            message=message,
            meta=meta,
        )
    )


def _promote_draft(
    db: Session,
    draft: LibraryDraft,
    extracted: library_extract.ExtractionResult,
    *,
    document: LibraryDocument | None,
    match_score: float | None,
    match_reason: dict | None,
    actor_id: int | None,
) -> LibraryDocument:
    if document is None:
        document = LibraryDocument(
            title=draft.title,
            project_id=draft.project_id,
            dept_id=draft.dept_id,
            category=draft.category,
            uploader_id=actor_id,
            status="active",
        )
        db.add(document)
        db.flush()
    else:
        # 只锁资料主表；资料模型上带 joined eager 关系，直接 FOR UPDATE 会作用到外连接。
        db.execute(
            select(LibraryDocument.id)
            .where(LibraryDocument.id == document.id)
            .with_for_update()
        ).scalar_one()
        document = db.execute(
            select(LibraryDocument)
            .where(LibraryDocument.id == document.id)
            .options(selectinload(LibraryDocument.versions))
        ).scalar_one()

    next_no = max((version.version_no for version in document.versions), default=0) + 1
    storage_key = library_storage.copy_to_version(draft, document, next_no)
    preview_key = library_storage.copy_derived_to_version(draft.preview_key, document.id, next_no, "preview.pdf")
    searchable_key = library_storage.copy_derived_to_version(
        draft.searchable_pdf_key, document.id, next_no, "searchable.pdf"
    )
    library_storage.copy_derived_to_version(
        extracted.sheet_preview_key,
        document.id,
        next_no,
        library_extract.SHEET_PREVIEW_FILENAME,
    )
    version = LibraryVersion(
        document_id=document.id,
        version_no=next_no,
        original_filename=draft.filename,
        storage_key=storage_key,
        preview_key=preview_key,
        searchable_pdf_key=searchable_key,
        content_type=draft.content_type,
        extension=draft.extension,
        size=draft.size,
        sha256=draft.sha256,
        status="ready",
        preview_status=extracted.preview_status,
        ocr_status=extracted.ocr_status,
        index_status="semantic" if any(chunk.get("embedding") for chunk in extracted.chunks) else "lexical",
        match_score=match_score,
        match_reason=match_reason,
        version_note=draft.version_note,
        uploaded_by=actor_id,
    )
    db.add(version)
    db.flush()
    for index, raw in enumerate(extracted.chunks):
        db.add(
            LibraryChunk(
                version_id=version.id,
                seq=index,
                content=str(raw.get("content") or "")[:100_000],
                locator=raw.get("locator"),
                page=raw.get("page"),
                sheet_name=raw.get("sheet_name"),
                row_from=raw.get("row_from"),
                row_to=raw.get("row_to"),
                ocr_used=bool(raw.get("ocr_used")),
                embedding_model=library_policy.EMBEDDING_MODEL if raw.get("embedding") else None,
                embedding=raw.get("embedding"),
            )
        )
    document.current_version_id = version.id
    draft.status = "resolved"
    draft.resolved_document_id = document.id
    draft.resolved_version_id = version.id
    draft.resolved_at = datetime.now(UTC).replace(tzinfo=None)
    draft.match_score = match_score
    draft.match_reason = match_reason
    add_event(
        db,
        document.id,
        "auto_merge" if match_reason and match_reason.get("decision") == "auto_merge" else "version",
        f"新增 V{next_no}",
        actor_id=actor_id,
        version_id=version.id,
        meta=match_reason,
    )
    return document


def _commit_promoted(
    db: Session,
    draft: LibraryDraft,
    document: LibraryDocument,
) -> LibraryDocument:
    """先提交版本元数据，再清理暂存，避免提交失败时原件一起消失。"""
    db.commit()
    library_storage.discard_staging(draft.storage_key)
    return document


def _find_exact_duplicate(db: Session, draft: LibraryDraft) -> LibraryVersion | None:
    stmt = apply_library_scope(
        select(LibraryVersion)
        .join(LibraryDocument, LibraryVersion.document_id == LibraryDocument.id)
        .where(
            LibraryVersion.sha256 == draft.sha256,
            LibraryDocument.deleted_at.is_(None),
            LibraryDocument.dept_id == draft.dept_id,
        ),
        None,
    )
    if draft.project_id is not None:
        stmt = stmt.where(LibraryDocument.project_id == draft.project_id)
    return db.execute(stmt.order_by(LibraryVersion.id.desc()).limit(1)).scalar_one_or_none()


def _embed_chunks(chunks: list[dict]) -> None:
    if not chunks or not library_embeddings.available():
        return
    vectors = library_embeddings.embed_texts([str(chunk["content"]) for chunk in chunks])
    for chunk, vector in zip(chunks, vectors, strict=False):
        chunk["embedding"] = vector


def _resolve_dept_id(
    db: Session,
    actor: User,
    project_id: int | None,
    data_scope: DataScope | None,
) -> int:
    if project_id is not None:
        return project_service.get_project(
            db,
            project_id,
            data_scope=data_scope,
            require_active=True,
        ).dept_id
    if data_scope is None:
        if actor.dept_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先配置部门")
        return actor.dept_id
    allowed = assignable_dept_ids(db, actor, data_scope)
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有可用的资料归属部门")
    dept_id = default_business_dept_id(db, actor, data_scope, actor.dept_id)
    if dept_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先配置可用的资料归属部门")
    return dept_id


def _get_document_unscoped(db: Session, document_id: int) -> LibraryDocument:
    document = db.get(LibraryDocument, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料不存在")
    return document


def _repair_current_version(db: Session, document: LibraryDocument) -> None:
    latest = db.execute(
        select(LibraryVersion)
        .where(LibraryVersion.document_id == document.id)
        .order_by(LibraryVersion.version_no.desc())
        .limit(1)
    ).scalar_one_or_none()
    document.current_version_id = latest.id if latest else None


def _decode_text(source: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return source.decode(encoding)
        except UnicodeDecodeError:
            continue
    return source.decode("utf-8", errors="replace")
