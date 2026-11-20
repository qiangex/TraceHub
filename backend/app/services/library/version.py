"""资料版本：历史、当前版本、重处理、拆分与候选匹配。"""

from fastapi import HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, selectinload

from app.core import library_policy
from app.core.data_scope import DataScope
from app.models import (
    LibraryChunk,
    LibraryDocument,
    LibraryImportTask,
    LibraryItemLink,
    LibraryJob,
    LibraryVersion,
    User,
)
from app.services.library import embeddings as library_embeddings
from app.services.library import extract as library_extract
from app.services.library import match as library_match
from app.services.library import storage as library_storage
from app.services.library.document import get_document
from app.services.library.event import add_event


def get_version(
    db: Session,
    version_id: int,
    data_scope: DataScope | None = None,
) -> LibraryVersion:
    """按 ID 读取资料版本。"""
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


def process_version(db: Session, version_id: int) -> LibraryVersion:
    """重新处理已归档版本；版本号和已有记录关联保持不变。"""
    version = db.get(LibraryVersion, version_id)
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料版本不存在")
    try:
        extracted = library_extract.extract(version.storage_key, version.extension, version.original_filename)
        library_embeddings.embed_chunks(extracted.chunks)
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


def set_current_version(
    db: Session,
    document: LibraryDocument,
    version: LibraryVersion,
    actor: User,
) -> LibraryDocument:
    """把指定版本设为资料当前版本。"""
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
    """把版本拆分为独立资料。"""
    db.execute(select(LibraryDocument.id).where(LibraryDocument.id == document.id).with_for_update()).scalar_one()
    db.refresh(version)
    if version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="版本不属于这份资料")
    source_version_no = version.version_no
    source_key = version.storage_key
    was_current = document.current_version_id == version.id
    new_document = LibraryDocument(
        title=_split_document_title(document.title),
        project_id=document.project_id,
        dept_id=document.dept_id,
        category=document.category,
        description=f"由 {document.title} 的 V{source_version_no} 拆分",
        uploader_id=actor.id,
        status="active",
    )
    db.add(new_document)
    db.flush()
    new_document_id = new_document.id
    try:
        library_storage.copy_version_to_document(version, new_document_id, 1)
        version.document_id = new_document_id
        version.version_no = 1
        db.execute(
            update(LibraryItemLink)
            .where(LibraryItemLink.version_id == version.id)
            .values(document_id=new_document_id)
        )
        # 任务的历史标题、版本号仍是快照，但实时来源指针必须跟随版本迁移。
        db.execute(
            update(LibraryImportTask)
            .where(LibraryImportTask.version_id == version.id)
            .values(document_id=new_document_id)
        )
        new_document.current_version_id = version.id
        # 会话关闭 autoflush，必须先提交版本归属到当前事务，再查询原资料剩余版本。
        db.flush()
        if was_current or not _has_current_version(db, document):
            _repair_current_version(db, document)
        add_event(db, document.id, "split_out", f"V{source_version_no} 已拆分为独立资料", actor_id=actor.id)
        add_event(db, new_document_id, "split_in", "由资料版本拆分创建", actor_id=actor.id, version_id=version.id)
        db.commit()
    except Exception:
        db.rollback()
        library_storage.delete_document_files(new_document_id)
        raise
    library_storage.delete_unused_version(db, document.id, source_key)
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


def _repair_current_version(db: Session, document: LibraryDocument) -> None:
    """修复资料当前版本指针。"""
    latest = db.execute(
        select(LibraryVersion)
        .where(LibraryVersion.document_id == document.id)
        .order_by(LibraryVersion.version_no.desc())
        .limit(1)
    ).scalar_one_or_none()
    document.current_version_id = latest.id if latest else None

def _has_current_version(db: Session, document: LibraryDocument) -> bool:
    """判断当前版本指针是否仍指向这份资料内的有效版本。"""
    if document.current_version_id is None:
        return False
    return db.execute(
        select(LibraryVersion.id).where(
            LibraryVersion.id == document.current_version_id,
            LibraryVersion.document_id == document.id,
        )
    ).scalar_one_or_none() is not None

def _split_document_title(title: str) -> str:
    """生成拆分资料标题，并为固定后缀预留数据库长度。"""
    suffix = "（拆分）"
    return f"{title[: 255 - len(suffix)]}{suffix}"
