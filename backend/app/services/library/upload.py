"""资料上传：暂存、自动归并、人工确认与版本落盘。"""

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core import library_policy
from app.core.config import settings
from app.core.data_scope import (
    DataScope,
    apply_library_scope,
    assignable_dept_ids,
    default_business_dept_id,
)
from app.models import (
    LibraryChunk,
    LibraryDocument,
    LibraryDraft,
    LibraryJob,
    LibraryVersion,
    User,
)
from app.schemas.library.upload import LibraryUploadResolveRequest
from app.services.ledger import project as project_service
from app.services.library import embeddings as library_embeddings
from app.services.library import extract as library_extract
from app.services.library import match as library_match
from app.services.library import storage as library_storage
from app.services.library.document import get_document
from app.services.library.event import add_event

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
        library_embeddings.embed_chunks(extracted.chunks)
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


def list_uploads(
    db: Session,
    *,
    data_scope: DataScope | None,
    batch_id: str | None = None,
    pending_only: bool = False,
) -> list[LibraryDraft]:
    """列出上传暂存记录。"""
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
    """按 ID 读取上传暂存记录。"""
    draft = db.get(LibraryDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="上传暂存不存在")
    if data_scope is not None and not data_scope.unrestricted:
        if draft.dept_id not in data_scope.dept_ids and not (
            data_scope.include_self and draft.uploader_id == data_scope.user_id
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="上传暂存不存在")
    return draft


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
    """把上传草稿转为正式资料版本。"""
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
    """查找内容完全相同的资料。"""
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


def _resolve_dept_id(
    db: Session,
    actor: User,
    project_id: int | None,
    data_scope: DataScope | None,
) -> int:
    """校验并确定上传资料归属部门。"""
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
    """不套数据范围读取资料，供权限校验前使用。"""
    document = db.get(LibraryDocument, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料不存在")
    return document
