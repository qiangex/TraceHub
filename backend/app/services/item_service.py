"""记录相关的核心业务逻辑。"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import (
    DataScope,
    apply_item_scope,
    apply_project_scope,
    assignable_dept_ids,
    can_access_user,
    default_business_dept_id,
)
from app.core.time import local_today
from app.db.base import utcnow
from app.models import Dept, Item, ItemStatus, LogKind, Priority, Project, Tag, UpdateLog, User
from app.models.enums import CLOSED_STATUSES, ITEM_STATUS_LABELS, PRIORITY_LABELS
from app.schemas.item import ItemBatchRequest, ItemCreate, ItemUpdate
from app.services import attachment_service, ticket_sync

STALE_DAYS_DEFAULT = 14


@dataclass
class ItemFilters:
    """列表查询条件。全部可选，组合即筛选器。"""

    q: str | None = None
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
    stmt = apply_item_scope(stmt, data_scope)
    if filters.deleted is True:
        # 回收站视图：只看已删除的
        stmt = stmt.where(Item.deleted_at.is_not(None))
    elif not filters.include_deleted:
        stmt = stmt.where(Item.deleted_at.is_(None))
    if filters.q:
        stmt = apply_keyword(stmt, filters.q)
    if filters.project_id is not None:
        stmt = stmt.where(Item.project_id == filters.project_id)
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
            Item.status.not_in(list(CLOSED_STATUSES)),
        )
    if filters.stale_only:
        threshold = utcnow() - timedelta(days=stale_days)
        stmt = stmt.where(Item.last_activity_at < threshold, Item.status.not_in(list(CLOSED_STATUSES)))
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
            Item.external_ref.ilike(pattern),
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
    (Item.priority == Priority.HIGH, 0),
    (Item.priority == Priority.MEDIUM, 1),
    else_=2,
)


def apply_sort(stmt: Select, sort: str) -> Select:
    descending = sort.startswith("-")
    key = sort.lstrip("-+")
    column = PRIORITY_RANK if key == "priority" else SORT_FIELDS.get(key, Item.updated_at)
    order = column.desc() if descending else column.asc()
    # 次级排序保证分页稳定
    return stmt.order_by(order, Item.id.desc())


def list_items(
    db: Session,
    filters: ItemFilters,
    page: int = 1,
    page_size: int = 20,
    data_scope: DataScope | None = None,
) -> tuple[list[Item], int]:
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
) -> Item:
    stmt = apply_item_scope(select(Item).where(Item.id == item_id), data_scope)
    if not include_deleted:
        stmt = stmt.where(Item.deleted_at.is_(None))
    item = db.execute(stmt).unique().scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")
    return item


def _resolve_tags(db: Session, tag_ids: list[int]) -> list[Tag]:
    if not tag_ids:
        return []
    tags = list(db.execute(select(Tag).where(Tag.id.in_(tag_ids))).scalars())
    missing = set(tag_ids) - {tag.id for tag in tags}
    if missing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"标签不存在: {sorted(missing)}")
    return tags


def create_item(
    db: Session,
    payload: ItemCreate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Item:
    project = ensure_project(db, payload.project_id, data_scope=data_scope)
    reporter = ensure_assignee(db, payload.reporter_id, data_scope=data_scope) if payload.reporter_id else actor
    ensure_assignee(db, payload.assignee_id, data_scope=data_scope)
    dept_id = _resolve_item_dept_id(
        db,
        actor,
        data_scope,
        payload.dept_id,
        project=project,
        reporter=reporter,
    )

    data = payload.model_dump(exclude={"tag_ids", "dept_id"})
    item = Item(**data)
    item.dept_id = dept_id
    if item.reporter_id is None:
        item.reporter_id = actor.id
    item.last_activity_at = utcnow()
    if item.status in CLOSED_STATUSES:
        item.completed_at = utcnow()
    item.tags = _resolve_tags(db, payload.tag_ids)

    db.add(item)
    db.flush()

    db.add(
        UpdateLog(
            item_id=item.id,
            author_id=actor.id,
            kind=LogKind.SYSTEM,
            body=f"创建了记录 {item.code}",
            occurred_at=item.created_at,
        )
    )
    db.commit()
    db.refresh(item)
    if item.external_ref:
        _notify_external(db, item, "created")
    return item


TRACKED_FIELDS = (
    "title",
    "type",
    "description",
    "project_id",
    "dept_id",
    "source",
    "raw_text",
    "reporter_id",
    "assignee_id",
    "priority",
    "due_date",
    "estimated_days",
    "external_ref",
)

# 字段变更写进时间线时用中文名，避免时间线上出现一排英文字段名
FIELD_LABELS = {
    "title": "标题",
    "type": "类型",
    "description": "描述",
    "project_id": "项目",
    "dept_id": "归属部门",
    "source": "来源",
    "raw_text": "原文",
    "reporter_id": "提出人",
    "assignee_id": "负责人",
    "priority": "优先级",
    "due_date": "截止日期",
    "estimated_days": "估点",
    "external_ref": "外部编号",
    "status": "状态",
    "tags": "标签",
}


def _field_names(fields: list[str]) -> list[str]:
    return [FIELD_LABELS.get(name, name) for name in fields]


def _notify_external(db: Session, item: Item, event: str) -> None:
    """状态变化推给外部工单系统。没绑外部编号或没配同步地址时是空操作。"""
    ticket_sync.notify(db, item, event=event)


def update_item(
    db: Session,
    item: Item,
    payload: ItemUpdate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Item:
    changes: list[str] = []
    data = payload.model_dump(exclude_unset=True, exclude={"tag_ids", "status"})

    project = None
    if "project_id" in data:
        project = ensure_project(db, data["project_id"], data_scope=data_scope)
    if "assignee_id" in data:
        ensure_assignee(db, data["assignee_id"], data_scope=data_scope)
    if "reporter_id" in data:
        ensure_assignee(db, data["reporter_id"], data_scope=data_scope)
    if "dept_id" in data:
        data["dept_id"] = _validate_dept_id(db, data["dept_id"], actor, data_scope)
    elif project is not None:
        data["dept_id"] = _validate_dept_id(db, project.dept_id, actor, data_scope)

    for field_name in TRACKED_FIELDS:
        if field_name in data and getattr(item, field_name) != data[field_name]:
            changes.append(field_name)
            setattr(item, field_name, data[field_name])

    if payload.tag_ids is not None:
        item.tags = _resolve_tags(db, payload.tag_ids)
        changes.append("tags")

    if payload.status is not None and payload.status != item.status:
        changes.append("status")
        _apply_status(item, payload.status)

    if changes:
        item.last_activity_at = utcnow()
        db.add(
            UpdateLog(
                item_id=item.id,
                author_id=actor.id,
                kind=LogKind.FIELD_CHANGE,
                body=f"更新了字段：{', '.join(_field_names(changes))}",
                meta={"fields": changes},
                occurred_at=item.last_activity_at,
            )
        )
    db.commit()
    db.refresh(item)
    if {"status", "external_ref"} & set(changes):
        _notify_external(db, item, "updated")
    return item


def _apply_status(item: Item, new_status: str) -> None:
    item.status = new_status
    if new_status in CLOSED_STATUSES:
        item.completed_at = utcnow()
    else:
        item.completed_at = None


def batch_update(
    db: Session,
    item_ids: list[int],
    payload: ItemBatchRequest,
    actor: User,
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """批量改状态 / 改项目 / 改负责人 / 加减标签。

    每条记录各写一条字段变更日志，保证批量操作也能在时间线上追溯。
    返回 (改动条数, 不存在的 ID)。
    """
    project = ensure_project(db, payload.project_id, data_scope=data_scope)
    project_dept_id = _validate_dept_id(db, project.dept_id, actor, data_scope) if project else None
    ensure_assignee(db, payload.assignee_id, data_scope=data_scope)
    add_tags = _resolve_tags(db, payload.add_tag_ids)
    remove_tag_ids = set(payload.remove_tag_ids)
    if remove_tag_ids:
        _resolve_tags(db, list(remove_tag_ids))  # 校验存在性，结果不用

    unique_ids = list(dict.fromkeys(item_ids))
    stmt = apply_item_scope(
        select(Item).where(Item.id.in_(unique_ids), Item.deleted_at.is_(None)),
        data_scope,
    )
    found = list(
        db.execute(stmt.options(selectinload(Item.tags)))
        .unique()
        .scalars()
    )
    missing = sorted(set(unique_ids) - {item.id for item in found})

    now = utcnow()
    updated = 0
    touched: list[Item] = []
    for item in found:
        changes: list[str] = []

        if payload.status is not None and payload.status != item.status:
            _apply_status(item, payload.status)
            changes.append("status")
            status_changed = True
        else:
            status_changed = False

        if project is not None:
            if item.project_id != payload.project_id:
                item.project_id = payload.project_id
                changes.append("project_id")
            if project_dept_id is not None and item.dept_id != project_dept_id:
                item.dept_id = project_dept_id
                changes.append("dept_id")

        if payload.clear_assignee and item.assignee_id is not None:
            item.assignee_id = None
            changes.append("assignee_id")
        elif payload.assignee_id is not None and item.assignee_id != payload.assignee_id:
            item.assignee_id = payload.assignee_id
            changes.append("assignee_id")

        if add_tags:
            existing_ids = {tag.id for tag in item.tags}
            for tag in add_tags:
                if tag.id not in existing_ids:
                    item.tags.append(tag)
            if len({tag.id for tag in item.tags}) != len(existing_ids):
                changes.append("tags")

        if remove_tag_ids:
            before = len(item.tags)
            item.tags = [tag for tag in item.tags if tag.id not in remove_tag_ids]
            if len(item.tags) != before:
                changes.append("tags")

        if not changes:
            continue

        item.last_activity_at = now
        if status_changed:
            touched.append(item)
        db.add(
            UpdateLog(
                item_id=item.id,
                author_id=actor.id,
                kind=LogKind.FIELD_CHANGE,
                body=f"批量更新了字段：{', '.join(_field_names(list(dict.fromkeys(changes))))}",
                meta={"fields": list(dict.fromkeys(changes)), "batch": True},
                occurred_at=now,
            )
        )
        updated += 1

    db.commit()
    for item in touched:
        _notify_external(db, item, "status_changed")
    return updated, missing


def batch_soft_delete(
    db: Session,
    item_ids: list[int],
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """批量移入回收站，返回 (删除条数, 不存在或无权访问的 ID)。"""
    unique_ids = list(dict.fromkeys(item_ids))
    stmt = apply_item_scope(
        select(Item).where(Item.id.in_(unique_ids), Item.deleted_at.is_(None)),
        data_scope,
    )
    found = list(db.execute(stmt).unique().scalars())
    missing = sorted(set(unique_ids) - {item.id for item in found})

    now = utcnow()
    for item in found:
        item.deleted_at = now
    db.commit()
    return len(found), missing


def purge_items(
    db: Session,
    item_ids: list[int],
    purge_all: bool,
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """只从回收站彻底删除记录，返回 (删除条数, 不存在或不在回收站的 ID)。"""
    if not purge_all and not item_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请选择要彻底删除的记录，或确认清空回收站",
        )
    if purge_all and item_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能同时指定记录和清空回收站",
        )

    unique_ids = list(dict.fromkeys(item_ids))
    if purge_all:
        stmt = apply_item_scope(select(Item).where(Item.deleted_at.is_not(None)), data_scope)
    else:
        stmt = apply_item_scope(
            select(Item).where(Item.id.in_(unique_ids), Item.deleted_at.is_not(None)),
            data_scope,
        )

    items = list(db.execute(stmt).unique().scalars())
    deleted_ids = [item.id for item in items]
    missing = sorted(set(unique_ids) - set(deleted_ids)) if not purge_all else []

    for item in items:
        db.delete(item)
    db.commit()
    attachment_service.delete_item_storage(deleted_ids)
    return len(items), missing


def change_status(
    db: Session,
    item: Item,
    new_status: str,
    actor: User,
    note: str | None = None,
    *,
    notify_external: bool = True,
) -> Item:
    """改状态并留痕。

    `notify_external=False` 用于"外部系统推过来的变化"：那边已经是新的，
    再反向推一次会让两边互相触发。
    """
    if new_status == item.status:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="状态未发生变化")

    previous = item.status
    _apply_status(item, new_status)
    item.last_activity_at = utcnow()

    label_from = ITEM_STATUS_LABELS.get(previous, previous)
    label_to = ITEM_STATUS_LABELS.get(new_status, new_status)
    body = note or f"状态从「{label_from}」变更为「{label_to}」"

    db.add(
        UpdateLog(
            item_id=item.id,
            author_id=actor.id,
            kind=LogKind.STATUS_CHANGE,
            body=body,
            meta={"from": previous, "to": new_status},
            occurred_at=item.last_activity_at,
        )
    )
    db.commit()
    db.refresh(item)
    if notify_external:
        _notify_external(db, item, "status_changed")
    return item


def add_log(db: Session, item: Item, body: str, actor: User | None, kind: str = LogKind.COMMENT) -> UpdateLog:
    log = UpdateLog(
        item_id=item.id,
        author_id=actor.id if actor else None,
        kind=kind,
        body=body,
        occurred_at=utcnow(),
    )
    item.last_activity_at = log.occurred_at
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def soft_delete(db: Session, item: Item) -> None:
    item.deleted_at = utcnow()
    db.commit()


def restore(db: Session, item: Item) -> Item:
    item.deleted_at = None
    db.commit()
    db.refresh(item)
    return item


def _bucket_key(item: Item, group_by: str) -> tuple[str, str]:
    """返回 (分组键, 展示名)。"""
    if group_by == "assignee":
        if item.assignee_id:
            return str(item.assignee_id), item.assignee.display_name if item.assignee else "未知成员"
        return "unassigned", "未指派"
    if group_by == "priority":
        return item.priority, PRIORITY_LABELS.get(item.priority, item.priority)
    if group_by == "project":
        if item.project_id:
            return str(item.project_id), item.project.name if item.project else "未知项目"
        return "none", "未归类"
    return item.status, ITEM_STATUS_LABELS.get(item.status, item.status)


def board_columns(items: list[Item], group_by: str = "status") -> list[dict]:
    """把记录分组为看板列。空分组也保留，避免看板列忽隐忽现。"""
    empty_buckets: dict[str, str] = {}
    if group_by == "status":
        empty_buckets = {status: ITEM_STATUS_LABELS[status] for status in ItemStatus}
    elif group_by == "priority":
        empty_buckets = {priority: PRIORITY_LABELS[priority] for priority in Priority}

    buckets: dict[str, dict] = {key: {"key": key, "label": label, "items": []} for key, label in empty_buckets.items()}
    for item in items:
        key, label = _bucket_key(item, group_by)
        buckets.setdefault(key, {"key": key, "label": label, "items": []})
        buckets[key]["items"].append(item)
    return list(buckets.values())


def ensure_project(
    db: Session,
    project_id: int | None,
    data_scope: DataScope | None = None,
) -> Project | None:
    if project_id is None:
        return None
    stmt = select(Project).where(Project.id == project_id)
    stmt = apply_project_scope(stmt, data_scope)
    project = db.execute(stmt).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目不存在")
    return project


def ensure_assignee(
    db: Session,
    user_id: int | None,
    data_scope: DataScope | None = None,
) -> User | None:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="负责人不存在")
    if not can_access_user(user, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
    return user


def _resolve_item_dept_id(
    db: Session,
    actor: User,
    data_scope: DataScope | None,
    preferred_dept_id: int | None,
    *,
    project: Project | None,
    reporter: User,
) -> int:
    if data_scope is None:
        dept_id = (
            preferred_dept_id
            or (project.dept_id if project else None)
            or reporter.dept_id
            or actor.dept_id
            or _first_active_dept_id(db)
        )
    else:
        allowed_ids = assignable_dept_ids(db, actor, data_scope)
        if preferred_dept_id is not None and preferred_dept_id not in allowed_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
        candidates = [
            preferred_dept_id,
            project.dept_id if project else None,
            reporter.dept_id,
            actor.dept_id,
        ]
        dept_id = next((item for item in candidates if item in allowed_ids), None)
        if dept_id is None:
            dept_id = default_business_dept_id(db, actor, data_scope)
    if dept_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    return dept_id


def _validate_dept_id(
    db: Session,
    dept_id: int | None,
    actor: User,
    data_scope: DataScope | None,
) -> int:
    if dept_id is None:
        dept_id = _first_active_dept_id(db) if data_scope is None else default_business_dept_id(db, actor, data_scope)
    if dept_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    if data_scope is not None and dept_id not in assignable_dept_ids(db, actor, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
    return dept_id


def _first_active_dept_id(db: Session) -> int | None:
    return db.execute(
        select(Dept.id).where(Dept.status == "0").order_by(Dept.id).limit(1)
    ).scalar_one_or_none()


def counts_by(
    db: Session,
    column,
    filters: ItemFilters,
    data_scope: DataScope | None = None,
) -> dict[str, int]:
    """按某个维度分组计数，供统计接口复用同一套筛选口径。"""
    stmt = apply_filters(
        select(column, func.count(Item.id)).select_from(Item),
        filters,
        data_scope=data_scope,
    ).group_by(column)
    return {str(key): count for key, count in db.execute(stmt).all()}
