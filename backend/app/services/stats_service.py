"""统计与报表。"""

from datetime import date, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import DataScope, apply_item_scope, apply_project_scope
from app.core.time import local_day_bounds, local_today
from app.db.base import utcnow
from app.models import Item, ItemStatus, ItemType, Project, User
from app.models.enums import (
    CLOSED_STATUSES,
    ITEM_STATUS_LABELS,
    ITEM_TYPE_LABELS,
    PRIORITY_LABELS,
    Priority,
)
from app.schemas.stats import CountBucket, Overview, TrendPoint
from app.services.item_service import STALE_DAYS_DEFAULT, ItemFilters, counts_by


def _scoped(stmt: Select, project_id: int | None, data_scope: DataScope | None = None) -> Select:
    """按角色数据范围和可选项目过滤统计口径。"""
    stmt = apply_item_scope(stmt, data_scope)
    if project_id is not None:
        stmt = stmt.where(Item.project_id == project_id)
    return stmt


def _count(db: Session, stmt: Select) -> int:
    return db.execute(stmt).scalar_one()


def overview(
    db: Session,
    project_id: int | None = None,
    stale_days: int = STALE_DAYS_DEFAULT,
    data_scope: DataScope | None = None,
) -> Overview:
    active = Item.deleted_at.is_(None)
    open_statuses = list(CLOSED_STATUSES)

    total = _count(db, _scoped(select(func.count(Item.id)).where(active), project_id, data_scope))
    open_total = _count(
        db,
        _scoped(
            select(func.count(Item.id)).where(active, Item.status.not_in(open_statuses)),
            project_id,
            data_scope,
        ),
    )
    overdue = _count(
        db,
        _scoped(
            select(func.count(Item.id)).where(
                active,
                Item.status.not_in(open_statuses),
                Item.due_date.is_not(None),
                Item.due_date < local_today(),
            ),
            project_id,
            data_scope,
        ),
    )
    stale = _count(
        db,
        _scoped(
            select(func.count(Item.id)).where(
                active,
                Item.status.not_in(open_statuses),
                Item.last_activity_at < utcnow() - timedelta(days=stale_days),
            ),
            project_id,
            data_scope,
        ),
    )
    due_today = _count(
        db,
        _scoped(
            select(func.count(Item.id)).where(
                active,
                Item.status.not_in(open_statuses),
                Item.due_date == local_today(),
            ),
            project_id,
            data_scope,
        ),
    )

    scope = ItemFilters(project_id=project_id)
    status_counts = counts_by(db, Item.status, scope, data_scope=data_scope)
    type_counts = counts_by(db, Item.type, scope, data_scope=data_scope)
    priority_counts = counts_by(db, Item.priority, scope, data_scope=data_scope)

    return Overview(
        total=total,
        open_total=open_total,
        overdue=overdue,
        stale=stale,
        due_today=due_today,
        by_status=[
            CountBucket(key=status, label=ITEM_STATUS_LABELS[status], count=status_counts.get(status, 0))
            for status in ItemStatus
        ],
        by_type=[
            CountBucket(key=item_type, label=ITEM_TYPE_LABELS[item_type], count=type_counts.get(item_type, 0))
            for item_type in ItemType
        ],
        by_priority=[
            CountBucket(key=priority, label=PRIORITY_LABELS[priority], count=priority_counts.get(priority, 0))
            for priority in Priority
        ],
    )


def project_summaries(
    db: Session,
    stale_days: int = STALE_DAYS_DEFAULT,
    data_scope: DataScope | None = None,
) -> list[dict]:
    projects = list(
        db.execute(
            apply_project_scope(select(Project), data_scope).order_by(Project.sort_order, Project.id)
        ).scalars()
    )
    today = local_today()
    stale_threshold = utcnow() - timedelta(days=stale_days)
    open_statuses = list(CLOSED_STATUSES)
    active = Item.deleted_at.is_(None)

    status_rows = db.execute(
        apply_item_scope(
            select(Item.project_id, Item.status, func.count(Item.id)).where(active),
            data_scope,
        ).group_by(Item.project_id, Item.status)
    ).all()
    overdue_map = dict(
        db.execute(
            apply_item_scope(
                select(Item.project_id, func.count(Item.id)).where(
                    active,
                    Item.status.not_in(open_statuses),
                    Item.due_date.is_not(None),
                    Item.due_date < today,
                ),
                data_scope,
            ).group_by(Item.project_id)
        ).all()
    )
    stale_map = dict(
        db.execute(
            apply_item_scope(
                select(Item.project_id, func.count(Item.id)).where(
                    active,
                    Item.status.not_in(open_statuses),
                    Item.last_activity_at < stale_threshold,
                ),
                data_scope,
            ).group_by(Item.project_id)
        ).all()
    )

    status_map: dict[int | None, dict[str, int]] = {}
    for project_id, status, count in status_rows:
        status_map.setdefault(project_id, {})[status] = count

    def build(
        lookup_key: int | None,
        display_id: int,
        name: str,
        dept_id: int | None = None,
        dept_name: str | None = None,
    ) -> dict:
        """lookup_key 用于查表（未归类为 None），display_id 是返回给前端的项目 ID。"""
        counts = status_map.get(lookup_key, {})
        return {
            "project_id": display_id,
            "name": name,
            "dept_id": dept_id,
            "dept_name": dept_name,
            "total": sum(counts.values()),
            "pending": counts.get(ItemStatus.PENDING, 0),
            "in_progress": counts.get(ItemStatus.IN_PROGRESS, 0),
            "done": counts.get(ItemStatus.DONE, 0),
            "on_hold": counts.get(ItemStatus.ON_HOLD, 0),
            "wont_do": counts.get(ItemStatus.WONT_DO, 0),
            "overdue": overdue_map.get(lookup_key, 0),
            "stale": stale_map.get(lookup_key, 0),
        }

    summaries = [
        build(project.id, project.id, project.name, project.dept_id, project.dept_name)
        for project in projects
    ]
    if status_map.get(None):
        summaries.append(build(None, 0, "未归类"))
    return summaries


def trend(
    db: Session,
    days: int = 30,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
) -> list[TrendPoint]:
    # 起点取本地日历日的 00:00，换算成 UTC 后与时间戳比较；分桶也先转本地时区，
    # 避免东八区凌晨创建的数据被算到前一天。
    start_day = local_today() - timedelta(days=days - 1)
    since = local_day_bounds(start_day)[0]
    active = Item.deleted_at.is_(None)
    created_day = func.date(func.timezone(settings.timezone, Item.created_at))
    completed_day = func.date(func.timezone(settings.timezone, Item.completed_at))

    def _as_date(value) -> date:
        return value if isinstance(value, date) else date.fromisoformat(str(value))

    created_map = {
        _as_date(day): count
        for day, count in db.execute(
            _scoped(
                select(created_day, func.count(Item.id))
                .where(active, Item.created_at >= since)
                .group_by(created_day),
                project_id,
                data_scope,
            )
        ).all()
    }
    completed_map = {
        _as_date(day): count
        for day, count in db.execute(
            _scoped(
                select(completed_day, func.count(Item.id))
                .where(active, Item.completed_at.is_not(None), Item.completed_at >= since)
                .group_by(completed_day),
                project_id,
                data_scope,
            )
        ).all()
    }

    return [
        TrendPoint(
            day=(current := start_day + timedelta(days=offset)),
            created=created_map.get(current, 0),
            completed=completed_map.get(current, 0),
        )
        for offset in range(days)
    ]


def workload(
    db: Session,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
) -> list[dict]:
    """每个成员当前在办量。"""
    stmt = (
        select(User.id, User.display_name, func.count(Item.id))
        .select_from(User)
        .join(Item, Item.assignee_id == User.id)
        .where(Item.deleted_at.is_(None), Item.status.not_in(list(CLOSED_STATUSES)))
        .group_by(User.id, User.display_name)
        .order_by(func.count(Item.id).desc())
    )
    stmt = _scoped(stmt, project_id, data_scope)
    return [
        {"user_id": user_id, "display_name": name, "open_count": count}
        for user_id, name, count in db.execute(stmt).all()
    ]
