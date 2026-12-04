"""记录查询：筛选条件、排序、列表与详情。"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_item_scope, apply_worklog_scope
from app.core.time import local_today
from app.db.base import utcnow
from app.models import Item, ItemPriority, Tag, Worklog
from app.models.enums import ITEM_CLOSED_STATUSES
from app.schemas.ledger.item import ItemDetail

STALE_DAYS_DEFAULT = 14


@dataclass
class ItemFilters:
    """列表查询条件。全部可选，组合即筛选器。"""

    keyword: str | None = None
    project_id: int | None = None
    type: list[str] = field(default_factory=list)
    status: list[str] = field(default_factory=list)
    priority: list[str] = field(default_factory=list)
    assignee_id: int | None = None
    reporter_id: int | None = None
    tag_id: int | None = None
    due_before: date | None = None
    due_after: date | None = None
    overdue_only: bool = False
    stale_only: bool = False
    created_after: datetime | None = None
    created_before: datetime | None = None
    completed_after: datetime | None = None
    completed_before: datetime | None = None
    include_deleted: bool = False
    deleted: bool | None = None
    sort: str = "-updated_at"


def apply_filters(
    stmt: Select,
    filters: ItemFilters,
    stale_days: int = STALE_DAYS_DEFAULT,
    data_scope: DataScope | None = None,
) -> Select:
    """把列表筛选条件套到查询上，列表、导出和看板共用同一套口径。"""
    stmt = apply_item_scope(stmt, data_scope)
    if filters.deleted is True:
        # 回收站视图：只看已删除的
        stmt = stmt.where(Item.deleted_at.is_not(None))
    elif not filters.include_deleted:
        stmt = stmt.where(Item.deleted_at.is_(None))
    if filters.keyword:
        stmt = apply_keyword(stmt, filters.keyword)
    if filters.project_id is not None:
        # 0 是前端“未归类”筛选的固定值，避免再增加一个平行参数。
        stmt = (
            stmt.where(Item.project_id.is_(None))
            if filters.project_id == 0
            else stmt.where(Item.project_id == filters.project_id)
        )
    if filters.type:
        stmt = stmt.where(Item.type.in_(filters.type))
    if filters.status:
        stmt = stmt.where(Item.status.in_(filters.status))
    if filters.priority:
        stmt = stmt.where(Item.priority.in_(filters.priority))
    if filters.assignee_id is not None:
        stmt = stmt.where(Item.assignee_id == filters.assignee_id)
    if filters.reporter_id is not None:
        stmt = stmt.where(Item.reporter_id == filters.reporter_id)
    if filters.tag_id is not None:
        stmt = stmt.where(Item.tags.any(Tag.id == filters.tag_id))
    if filters.due_before is not None:
        stmt = stmt.where(Item.due_date.is_not(None), Item.due_date <= filters.due_before)
    if filters.due_after is not None:
        stmt = stmt.where(Item.due_date.is_not(None), Item.due_date >= filters.due_after)
    if filters.overdue_only:
        stmt = stmt.where(
            Item.due_date.is_not(None),
            Item.due_date < local_today(),
            Item.status.not_in(list(ITEM_CLOSED_STATUSES)),
        )
    if filters.stale_only:
        threshold = utcnow() - timedelta(days=stale_days)
        stmt = stmt.where(Item.last_activity_at < threshold, Item.status.not_in(list(ITEM_CLOSED_STATUSES)))
    if filters.created_after is not None:
        stmt = stmt.where(Item.created_at >= filters.created_after)
    if filters.created_before is not None:
        stmt = stmt.where(Item.created_at <= filters.created_before)
    if filters.completed_after is not None:
        stmt = stmt.where(Item.completed_at.is_not(None), Item.completed_at >= filters.completed_after)
    if filters.completed_before is not None:
        stmt = stmt.where(Item.completed_at.is_not(None), Item.completed_at <= filters.completed_before)
    return stmt


def apply_keyword(stmt: Select, keyword: str) -> Select:
    """关键词检索。

    中文场景下子串匹配（LIKE）比需要分词的全文本检索更可靠，
    因此第一版统一走 LIKE，待数据量上来再切 Meilisearch / OpenSearch。
    """
    pattern = f"%{keyword.strip()}%"
    return stmt.where(
        or_(
            Item.title.ilike(pattern),
            Item.description.ilike(pattern),
            Item.raw_text.ilike(pattern),
            Item.source.ilike(pattern),
        )
    )


SORT_FIELDS = {
    "title": Item.title,
    "created_at": Item.created_at,
    "updated_at": Item.updated_at,
    "last_activity_at": Item.last_activity_at,
    "due_date": Item.due_date,
    "id": Item.id,
}

# 优先级是字符串枚举，直接 order by 排出来是 high / low / medium，等于没排；
# 给一份名次，升序就是"高在前"——这也是点表头第一次点出来想要的结果。
PRIORITY_RANK = case(
    (Item.priority == ItemPriority.HIGH, 0),
    (Item.priority == ItemPriority.MEDIUM, 1),
    else_=2,
)


def apply_sort(stmt: Select, sort: str) -> Select:
    """按请求字段排序，并追加 id 作为稳定分页的次级排序。"""
    descending = sort.startswith("-")
    key = sort.lstrip("-+")
    column = PRIORITY_RANK if key == "priority" else SORT_FIELDS.get(key, Item.updated_at)
    order = column.desc() if descending else column.asc()
    return stmt.order_by(order, Item.id.desc())


def list_items(
    db: Session,
    filters: ItemFilters,
    page: int = 1,
    page_size: int = 20,
    data_scope: DataScope | None = None,
) -> tuple[list[Item], int]:
    """分页查询记录，同时返回同一筛选条件下的总数。"""
    count_stmt = apply_filters(
        select(func.count(Item.id.distinct())).select_from(Item),
        filters,
        data_scope=data_scope,
    )
    total = db.execute(count_stmt).scalar_one()

    stmt = apply_filters(select(Item), filters, data_scope=data_scope)
    stmt = apply_sort(stmt, filters.sort)
    stmt = stmt.options(selectinload(Item.tags))
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    return list(db.execute(stmt).unique().scalars()), total


def get_item(
    db: Session,
    item_id: int,
    include_deleted: bool = False,
    data_scope: DataScope | None = None,
    *,
    for_update: bool = False,
) -> Item:
    """按 id 读取记录；默认排除回收站，不存在时抛 404。"""
    stmt = apply_item_scope(select(Item).where(Item.id == item_id), data_scope)
    if not include_deleted:
        stmt = stmt.where(Item.deleted_at.is_(None))
    if for_update:
        stmt = stmt.with_for_update(of=Item).execution_options(populate_existing=True)
    item = db.execute(stmt).unique().scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")
    return item


def build_item_detail(db: Session, item: Item, data_scope: DataScope) -> ItemDetail:
    """详情的工时小结与工时列表使用同一数据范围，避免 ORM 关系泄漏他人工时。"""
    days, count = db.execute(
        apply_worklog_scope(
            select(func.coalesce(func.sum(Worklog.days), 0), func.count(Worklog.id))
            .where(Worklog.item_id == item.id),
            data_scope,
        )
    ).one()
    return ItemDetail.model_validate(item).model_copy(update={"actual_days": float(days), "worklog_count": count})
