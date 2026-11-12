"""相似记录查重。"""

from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_item_scope
from app.models import Item


def similar_items(
    db: Session,
    title: str,
    exclude_id: int | None = None,
    project_id: int | None = None,
    limit: int = 5,
    threshold: float = 0.45,
    data_scope: DataScope | None = None,
) -> list[dict]:
    """按标题相似度查重；第一版不依赖外部模型，后续可替换为向量近邻。"""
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
