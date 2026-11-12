"""资料版本候选召回与相似度判断。"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from sqlalchemy import Float, bindparam, cast, select
from sqlalchemy.orm import Session, selectinload

from app.core import library_policy
from app.core.data_scope import DataScope, apply_library_scope
from app.models import LibraryChunk, LibraryDocument, LibraryVersion
from app.models.types import VectorType
from app.services.library import embeddings as library_embeddings

VERSION_NOISE_RE = re.compile(
    r"(?:最终版?|修改版?|修订版?|定稿|终稿|副本|拷贝|新版|旧版|"
    r"[（(]?\s*v(?:er(?:sion)?)?\s*\d+(?:\.\d+)*\s*[)）]?|"
    r"[（(]?\s*第?\s*\d+\s*版\s*[)）]?|"
    r"\d{4}[-_.年]\d{1,2}[-_.月]\d{1,2}日?|"
    r"[-_ ]+(?:final|copy|new|old)\b)",
    re.IGNORECASE,
)
NON_TEXT_RE = re.compile(r"[\s，,。.!！?？；;：:、（）()【】\[\]《》<>\"'“”‘’—\-_/\\]+")
HEADING_RE = re.compile(
    r"^\s{0,3}(?:#{1,6}\s+.+|[一二三四五六七八九十]+[、.．]|\d+(?:\.\d+)*[、.．]?\s+\S)",
    re.MULTILINE,
)


@dataclass
class MatchCandidate:
    """资料相似匹配候选。"""
    document: LibraryDocument
    version: LibraryVersion | None
    score: float
    content_score: float
    name_score: float
    structure_score: float
    reason: dict


def normalize_name(filename: str) -> str:
    """把资料名归一化后用于相似度比较。"""
    stem = Path(filename or "").stem
    stem = VERSION_NOISE_RE.sub("", stem)
    return NON_TEXT_RE.sub("", stem).lower()


def find_candidates(
    db: Session,
    *,
    filename: str,
    text: str,
    dept_id: int,
    project_id: int | None,
    category: str,
    data_scope: DataScope | None,
    exclude_document_id: int | None = None,
    limit: int = 5,
) -> list[MatchCandidate]:
    """同项目/同部门内先粗排、再精算当前版本相似度。"""
    stmt = apply_library_scope(
        select(LibraryDocument).where(
            LibraryDocument.deleted_at.is_(None),
            LibraryDocument.status == "active",
            LibraryDocument.dept_id == dept_id,
        ),
        data_scope,
    ).options(selectinload(LibraryDocument.current_version))
    if exclude_document_id is not None:
        stmt = stmt.where(LibraryDocument.id != exclude_document_id)
    if project_id is not None:
        stmt = stmt.where(LibraryDocument.project_id == project_id)
    docs = list(db.execute(stmt.limit(library_policy.MATCH_SCAN_LIMIT)).scalars())
    semantic_ids = _semantic_candidate_ids(
        db,
        text=text,
        dept_id=dept_id,
        project_id=project_id,
        data_scope=data_scope,
    )

    preliminary: list[tuple[float, LibraryDocument, LibraryVersion, float, float]] = []
    for document in docs:
        version = document.current_version
        if version is None:
            continue
        name_score = SequenceMatcher(
            None,
            normalize_name(filename),
            normalize_name(version.original_filename),
        ).ratio()
        metadata_score = _metadata_score(document, category)
        recall_score = name_score * 0.70 + metadata_score * 0.20 + (0.10 if document.id in semantic_ids else 0)
        preliminary.append((recall_score, document, version, name_score, metadata_score))

    preliminary.sort(key=lambda item: item[0], reverse=True)
    shortlisted = preliminary[: library_policy.MATCH_DETAIL_LIMIT]
    shortlisted_ids = {item[1].id for item in shortlisted}
    for item in preliminary:
        if item[1].id in semantic_ids and item[1].id not in shortlisted_ids:
            shortlisted.append(item)
            shortlisted_ids.add(item[1].id)

    version_ids = [item[2].id for item in shortlisted]
    chunks_by_version: dict[int, list[str]] = {}
    if version_ids:
        for chunk in db.execute(
            select(LibraryChunk)
            .where(LibraryChunk.version_id.in_(version_ids))
            .order_by(LibraryChunk.version_id, LibraryChunk.seq)
        ).scalars():
            chunks_by_version.setdefault(chunk.version_id, []).append(chunk.content)

    candidates: list[MatchCandidate] = []
    for _recall_score, document, version, name_score, metadata_score in shortlisted:
        current_text = "\n\n".join(chunks_by_version.get(version.id, []))
        content_score = content_similarity(text, current_text)
        structure_score = structure_similarity(text, current_text)
        score = (
            content_score * 0.55
            + name_score * 0.20
            + structure_score * 0.15
            + metadata_score * 0.10
        )
        reason = {
            "content_similarity": round(content_score, 4),
            "filename_similarity": round(name_score, 4),
            "structure_similarity": round(structure_score, 4),
            "same_project": project_id is not None and document.project_id == project_id,
            "same_category": document.category == category,
            "candidate_filename": version.original_filename,
        }
        candidates.append(
            MatchCandidate(
                document=document,
                version=version,
                score=score,
                content_score=content_score,
                name_score=name_score,
                structure_score=structure_score,
                reason=reason,
            )
        )
    candidates.sort(key=lambda item: item.score, reverse=True)
    return candidates[:limit]


def _semantic_candidate_ids(
    db: Session,
    *,
    text: str,
    dept_id: int,
    project_id: int | None,
    data_scope: DataScope | None,
) -> set[int]:
    """用向量检索召回相似资料候选。"""
    vector = library_embeddings.embed_query(text[:4000])
    if not vector:
        return set()
    distance = cast(
        LibraryChunk.embedding.op("<=>")(
            bindparam(
                "match_embedding",
                value=vector,
                type_=VectorType(library_policy.EMBEDDING_DIMENSIONS),
            )
        ),
        Float,
    )
    stmt = (
        select(LibraryVersion.document_id)
        .join(LibraryChunk, LibraryChunk.version_id == LibraryVersion.id)
        .join(LibraryDocument, LibraryVersion.document_id == LibraryDocument.id)
        .where(
            LibraryDocument.deleted_at.is_(None),
            LibraryDocument.status == "active",
            LibraryDocument.dept_id == dept_id,
            LibraryDocument.current_version_id == LibraryVersion.id,
            LibraryChunk.embedding.is_not(None),
        )
        .order_by(distance)
        .limit(library_policy.MATCH_SEMANTIC_LIMIT * 3)
    )
    if project_id is not None:
        stmt = stmt.where(LibraryDocument.project_id == project_id)
    stmt = apply_library_scope(stmt, data_scope)
    ids: list[int] = []
    for document_id in db.execute(stmt).scalars():
        if document_id not in ids:
            ids.append(document_id)
        if len(ids) >= library_policy.MATCH_SEMANTIC_LIMIT:
            break
    return set(ids)


def content_similarity(left: str, right: str) -> float:
    """短文本用序列相似度，长文本用字符三元组重合度，避免超长文档比较过慢。"""
    left_norm = NON_TEXT_RE.sub("", left)
    right_norm = NON_TEXT_RE.sub("", right)
    if not left_norm or not right_norm:
        return 0.0
    if len(left_norm) <= 12_000 and len(right_norm) <= 12_000:
        return SequenceMatcher(None, left_norm, right_norm).ratio()
    left_grams = _shingles(left_norm[:200_000])
    right_grams = _shingles(right_norm[:200_000])
    if not left_grams or not right_grams:
        return 0.0
    return len(left_grams & right_grams) / len(left_grams | right_grams)


def structure_similarity(left: str, right: str) -> float:
    """计算两份资料的结构相似度。"""
    left_heads = _headings(left)
    right_heads = _headings(right)
    if not left_heads or not right_heads:
        return 0.0
    return len(left_heads & right_heads) / len(left_heads | right_heads)


def _metadata_score(document: LibraryDocument, category: str) -> float:
    """计算标题、项目等元数据相似分。"""
    score = 0.4
    if document.category == category:
        score += 0.6
    return score


def _headings(text: str) -> set[str]:
    """提取文本标题用于比较。"""
    return {NON_TEXT_RE.sub("", item).lower() for item in HEADING_RE.findall(text[:100_000]) if item.strip()}


def _shingles(text: str, size: int = 3) -> set[int]:
    """生成用于内容相似度的字符片段。"""
    if len(text) < size:
        return {hash(text)}
    return {hash(text[index : index + size]) for index in range(0, len(text) - size + 1, 2)}
