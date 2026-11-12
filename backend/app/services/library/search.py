"""资料关键词与语义混合检索。"""

from dataclasses import dataclass

from sqlalchemy import Float, bindparam, cast, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core import library_policy
from app.core.data_scope import DataScope, apply_library_scope
from app.models import LibraryChunk, LibraryDocument, LibraryVersion
from app.models.types import VectorType
from app.services.library import embeddings as library_embeddings


@dataclass
class DocumentHitData:
    """资料检索命中数据。"""
    document: LibraryDocument
    version: LibraryVersion
    snippet: str | None
    locator: dict | None
    match_type: str
    score: float
    duplicate_count: int = 0


def search_documents(
    db: Session,
    keyword: str,
    *,
    limit: int = 20,
    data_scope: DataScope | None = None,
    project_id: int | None = None,
    category: str | None = None,
    extension: str | None = None,
    uploader_id: int | None = None,
    include_history: bool = False,
) -> list[DocumentHitData]:
    """检索资料并返回混合排序结果。"""
    keyword = keyword.strip()
    if not keyword:
        return []
    filters = {
        "project_id": project_id,
        "category": category,
        "extension": extension,
        "uploader_id": uploader_id,
    }
    lexical = _lexical_hits(
        db,
        keyword,
        limit=limit * 3,
        data_scope=data_scope,
        include_history=include_history,
        **filters,
    )
    semantic = _semantic_hits(
        db,
        keyword,
        limit=limit * 3,
        data_scope=data_scope,
        include_history=include_history,
        **filters,
    )
    # 历史版本检索必须按“资料 + 版本”合并；只按 document_id 会把 V1/V2 的证据互相覆盖。
    merged: dict[tuple[int, int], dict] = {}
    for rank, hit in enumerate(lexical, start=1):
        key = (hit.document.id, hit.version.id)
        entry = merged.setdefault(key, {"hit": hit, "score": 0.0})
        entry["score"] += 1 / (60 + rank)
        if hit.score > entry["hit"].score:
            entry["hit"] = hit
    for rank, hit in enumerate(semantic, start=1):
        key = (hit.document.id, hit.version.id)
        entry = merged.setdefault(key, {"hit": hit, "score": 0.0})
        entry["score"] += 1 / (60 + rank)
        if hit.score > entry["hit"].score:
            entry["hit"] = hit
    ordered = sorted(merged.values(), key=lambda item: item["score"], reverse=True)
    return _merge_duplicate_files(ordered)[:limit]


def _lexical_hits(
    db: Session,
    keyword: str,
    *,
    limit: int,
    data_scope: DataScope | None,
    project_id: int | None,
    category: str | None,
    extension: str | None,
    uploader_id: int | None,
    include_history: bool,
) -> list[DocumentHitData]:
    """执行关键词检索并生成命中。"""
    pattern = f"%{keyword}%"
    hits: list[DocumentHitData] = []
    title_stmt = apply_library_scope(
        select(LibraryDocument)
        .where(
            LibraryDocument.deleted_at.is_(None),
            or_(LibraryDocument.title.ilike(pattern), LibraryDocument.description.ilike(pattern)),
        )
        .options(selectinload(LibraryDocument.current_version))
        .limit(limit),
        data_scope,
    )
    title_stmt = _apply_filters(
        title_stmt,
        project_id=project_id,
        category=category,
        extension=extension,
        uploader_id=uploader_id,
    )
    for document in db.execute(title_stmt).scalars():
        if document.current_version is None:
            continue
        hits.append(
            DocumentHitData(
                document=document,
                version=document.current_version,
                snippet=_highlight(document.description or document.title, keyword),
                locator=None,
                match_type="title",
                score=1.0,
            )
        )

    filename_stmt = apply_library_scope(
        select(LibraryVersion, LibraryDocument)
        .join(LibraryDocument, LibraryVersion.document_id == LibraryDocument.id)
        .where(
            LibraryDocument.deleted_at.is_(None),
            LibraryVersion.original_filename.ilike(pattern),
        )
        .order_by(LibraryVersion.created_at.desc(), LibraryVersion.version_no.desc())
        .limit(limit),
        data_scope,
    )
    if not include_history:
        filename_stmt = filename_stmt.where(LibraryDocument.current_version_id == LibraryVersion.id)
    filename_stmt = _apply_filters(
        filename_stmt,
        project_id=project_id,
        category=category,
        extension=extension,
        uploader_id=uploader_id,
        version_extension=LibraryVersion.extension,
    )
    for version, document in db.execute(filename_stmt).all():
        hits.append(
            DocumentHitData(
                document=document,
                version=version,
                snippet=_highlight(version.original_filename, keyword),
                locator=None,
                match_type="filename",
                score=0.95,
            )
        )

    content_stmt = apply_library_scope(
        select(LibraryChunk, LibraryVersion, LibraryDocument)
        .join(LibraryVersion, LibraryChunk.version_id == LibraryVersion.id)
        .join(LibraryDocument, LibraryVersion.document_id == LibraryDocument.id)
        .where(
            LibraryDocument.deleted_at.is_(None),
            LibraryChunk.content.ilike(pattern),
        )
        .order_by(LibraryVersion.created_at.desc(), LibraryChunk.seq.asc())
        .limit(limit),
        data_scope,
    )
    if not include_history:
        content_stmt = content_stmt.where(LibraryDocument.current_version_id == LibraryVersion.id)
    content_stmt = _apply_filters(
        content_stmt,
        project_id=project_id,
        category=category,
        extension=extension,
        uploader_id=uploader_id,
        version_extension=LibraryVersion.extension,
    )
    for chunk, version, document in db.execute(content_stmt).all():
        hits.append(
            DocumentHitData(
                document=document,
                version=version,
                snippet=_highlight(chunk.content, keyword),
                locator=chunk.locator,
                match_type="keyword",
                score=0.9,
            )
        )
    return _dedupe(hits)


def _semantic_hits(
    db: Session,
    keyword: str,
    *,
    limit: int,
    data_scope: DataScope | None,
    project_id: int | None,
    category: str | None,
    extension: str | None,
    uploader_id: int | None,
    include_history: bool,
) -> list[DocumentHitData]:
    """执行向量检索并生成命中。"""
    vector = library_embeddings.embed_query(keyword)
    if not vector:
        return []
    distance = cast(
        LibraryChunk.embedding.op("<=>")(
            bindparam(
                "query_embedding",
                value=vector,
                type_=VectorType(library_policy.EMBEDDING_DIMENSIONS),
            )
        ),
        Float,
    ).label("distance")
    stmt = apply_library_scope(
        select(LibraryChunk, LibraryVersion, LibraryDocument, distance)
        .join(LibraryVersion, LibraryChunk.version_id == LibraryVersion.id)
        .join(LibraryDocument, LibraryVersion.document_id == LibraryDocument.id)
        .where(
            LibraryDocument.deleted_at.is_(None),
            LibraryChunk.embedding.is_not(None),
        )
        .order_by(distance)
        .limit(limit),
        data_scope,
    )
    if not include_history:
        stmt = stmt.where(LibraryDocument.current_version_id == LibraryVersion.id)
    stmt = _apply_filters(
        stmt,
        project_id=project_id,
        category=category,
        extension=extension,
        uploader_id=uploader_id,
        version_extension=LibraryVersion.extension,
    )
    hits: list[DocumentHitData] = []
    for chunk, version, document, value in db.execute(stmt).all():
        similarity = max(0.0, 1.0 - float(value))
        if similarity < library_policy.SEARCH_SEMANTIC_MIN_SCORE:
            continue
        hits.append(
            DocumentHitData(
                document=document,
                version=version,
                snippet=_snippet(chunk.content),
                locator=chunk.locator,
                match_type="semantic",
                score=similarity,
            )
        )
    return _dedupe(hits)


def _apply_filters(
    stmt,
    *,
    project_id: int | None,
    category: str | None,
    extension: str | None,
    uploader_id: int | None,
    version_extension=None,
):
    """给资料检索追加筛选条件。"""
    if project_id is not None:
        stmt = stmt.where(LibraryDocument.project_id == project_id)
    if category:
        stmt = stmt.where(LibraryDocument.category == category)
    if extension:
        normalized = extension.lower()
        if not normalized.startswith("."):
            normalized = f".{normalized}"
        if version_extension is None:
            stmt = stmt.where(
                LibraryDocument.current_version.has(LibraryVersion.extension == normalized)
            )
        else:
            stmt = stmt.where(version_extension == normalized)
    if uploader_id is not None:
        stmt = stmt.where(LibraryDocument.uploader_id == uploader_id)
    return stmt


def _dedupe(hits: list[DocumentHitData]) -> list[DocumentHitData]:
    """合并重复命中并保留最高分。"""
    best: dict[tuple[int, int], DocumentHitData] = {}
    for hit in hits:
        key = (hit.document.id, hit.version.id)
        current = best.get(key)
        if current is None or hit.score > current.score:
            best[key] = hit
    return list(best.values())


def _merge_duplicate_files(entries: list[dict]) -> list[DocumentHitData]:
    """同一文件被重复上传成多份资料时，只保留排名最高的一份。

    去重键用版本文件的 sha256，而不是资料 ID：用户看到的是同一个文件，
    不应该在“原文线索”里出现两次。被合并的数量回传前端，避免悄悄丢结果。
    """
    merged: dict[str, DocumentHitData] = {}
    for entry in entries:
        hit: DocumentHitData = entry["hit"]
        hit.score = round(float(entry["score"]), 6)
        digest = hit.version.sha256
        current = merged.get(digest)
        if current is None:
            merged[digest] = hit
        else:
            current.duplicate_count += 1 + hit.duplicate_count
    return list(merged.values())


def _highlight(text: str | None, keyword: str, window: int = 70) -> str | None:
    """为命中片段添加高亮标记。"""
    if not text:
        return None
    position = text.lower().find(keyword.lower())
    if position < 0:
        return _snippet(text)
    start = max(0, position - window)
    end = min(len(text), position + len(keyword) + window)
    return f"{'…' if start else ''}{text[start:end]}{'…' if end < len(text) else ''}"


def _snippet(text: str, size: int = 150) -> str:
    """截取命中位置附近的摘要。"""
    clean = " ".join(text.split())
    return f"{clean[:size]}…" if len(clean) > size else clean
