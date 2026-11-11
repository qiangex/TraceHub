"""统一检索：记录 + 资料 + 项目 + 标签。"""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_item_scope, apply_project_scope
from app.models import Item, Project, Tag
from app.services.item_service import ItemFilters, list_items
from app.services.library_search import search_documents


def highlight(text: str | None, keyword: str, window: int = 60) -> str | None:
    """截取关键词附近的片段，供前端展示匹配上下文。"""
    if not text or not keyword:
        return None
    lowered = text.lower()
    position = lowered.find(keyword.lower())
    if position < 0:
        return None
    start = max(0, position - window)
    end = min(len(text), position + len(keyword) + window)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    return f"{prefix}{text[start:end]}{suffix}"


def search(
    db: Session,
    keyword: str,
    limit: int = 20,
    data_scope: DataScope | None = None,
    *,
    project_id: int | None = None,
    category: str | None = None,
    extension: str | None = None,
    uploader_id: int | None = None,
    include_history: bool = False,
) -> dict:
    keyword = keyword.strip()
    if not keyword:
        return {"items": [], "documents": [], "projects": [], "tags": [], "total": 0, "document_total": 0}

    item_filters = ItemFilters(q=keyword, sort="-last_activity_at")
    items, total = list_items(
        db,
        item_filters,
        page=1,
        page_size=limit,
        data_scope=data_scope,
    )

    pattern = f"%{keyword}%"
    projects = list(
        db.execute(
            apply_project_scope(
                select(Project).where(
                    or_(Project.name.ilike(pattern), Project.description.ilike(pattern))
                ),
                data_scope,
            ).limit(limit)
        ).scalars()
    )
    tags = list(db.execute(select(Tag).where(Tag.name.ilike(pattern)).limit(limit)).scalars())

    results = []
    for item in items:
        snippet = highlight(item.description, keyword) or highlight(item.raw_text, keyword)
        results.append({"item": item, "snippet": snippet})
    documents = search_documents(
        db,
        keyword,
        limit=limit,
        data_scope=data_scope,
        project_id=project_id,
        category=category,
        extension=extension,
        uploader_id=uploader_id,
        include_history=include_history,
    )

    return {
        "items": results,
        "documents": [
            {
                "document": hit.document,
                "version": hit.version,
                "snippet": hit.snippet,
                "locator": hit.locator,
                "match_type": hit.match_type,
                "score": hit.score,
                "ocr_used": bool(hit.version and hit.version.ocr_status == "done"),
                "duplicate_count": hit.duplicate_count,
            }
            for hit in documents
        ],
        "projects": projects,
        "tags": tags,
        "total": total,
        "document_total": len(documents),
    }


def similar_items(
    db: Session,
    title: str,
    exclude_id: int | None = None,
    project_id: int | None = None,
    limit: int = 5,
    threshold: float = 0.45,
    data_scope: DataScope | None = None,
) -> list[dict]:
    """相似记录查重。

    第一版用字符/词元重叠度计算，不依赖外部模型；
    接入 Embedding 后把这里换成向量近邻即可，接口不变。
    """
    from difflib import SequenceMatcher

    stmt = apply_item_scope(select(Item).where(Item.deleted_at.is_(None)), data_scope)
    if project_id:
        stmt = stmt.where(Item.project_id == project_id)
    if exclude_id:
        stmt = stmt.where(Item.id != exclude_id)
    stmt = stmt.options(selectinload(Item.tags)).order_by(Item.updated_at.desc()).limit(300)

    target = title.strip().lower()
    scored: list[tuple[float, Item]] = []
    for item in db.execute(stmt).unique().scalars():
        ratio = SequenceMatcher(None, target, item.title.lower()).ratio()
        if ratio >= threshold:
            scored.append((ratio, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [{"item": item, "score": round(score, 3)} for score, item in scored[:limit]]
