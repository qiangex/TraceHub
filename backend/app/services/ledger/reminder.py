"""提醒计算。

四类提醒，全部只看未闭环的记录：

- overdue    已超期
- due_today  今天到期
- due_soon   N 天内到期
- stale      超过 N 天没有任何更新（跟进记录、状态变更都算活动）
"""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_item_scope
from app.core.time import local_today
from app.db.base import utcnow
from app.models import Item
from app.models.enums import ITEM_CLOSED_STATUSES
from app.services.ledger.item import STALE_DAYS_DEFAULT

DEFAULT_HORIZON_DAYS = 3

KIND_LEVEL = {
    "overdue": "danger",
    "due_today": "warning",
    "due_soon": "info",
    "stale": "warning",
}


def _open_items(
    db: Session,
    user_id: int | None,
    data_scope: DataScope | None = None,
) -> list[Item]:
    """返回未关闭且未删除的记录查询。"""
    stmt = (
        select(Item)
        .where(Item.deleted_at.is_(None), Item.status.not_in(list(ITEM_CLOSED_STATUSES)))
        .options(selectinload(Item.tags))
    )
    stmt = apply_item_scope(stmt, data_scope)
    if user_id is not None:
        stmt = stmt.where(Item.assignee_id == user_id)
    return list(db.execute(stmt).unique().scalars())


def collect_reminders(
    db: Session,
    user_id: int | None = None,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    stale_days: int = STALE_DAYS_DEFAULT,
    limit: int = 50,
    data_scope: DataScope | None = None,
    kind: str | None = None,
    offset: int = 0,
) -> dict:
    """返回 {summary, items}。items 已按紧要程度排序：超期 → 今日 → 即将 → 停滞。"""
    today = local_today()
    stale_before = utcnow() - timedelta(days=stale_days)

    reminders: list[dict] = []
    summary = {"overdue": 0, "due_today": 0, "due_soon": 0, "stale": 0}

    for item in _open_items(db, user_id, data_scope):
        if item.due_date is not None:
            delta = (item.due_date - today).days
            if delta < 0:
                summary["overdue"] += 1
                reminders.append(
                    {
                        "kind": "overdue",
                        "level": KIND_LEVEL["overdue"],
                        "title": f"{item.code} 已超期 {abs(delta)} 天",
                        "detail": item.title,
                        "item": item,
                    }
                )
                continue
            if delta == 0:
                summary["due_today"] += 1
                reminders.append(
                    {
                        "kind": "due_today",
                        "level": KIND_LEVEL["due_today"],
                        "title": f"{item.code} 今天到期",
                        "detail": item.title,
                        "item": item,
                    }
                )
                continue
            if delta <= horizon_days:
                summary["due_soon"] += 1
                reminders.append(
                    {
                        "kind": "due_soon",
                        "level": KIND_LEVEL["due_soon"],
                        "title": f"{item.code} {delta} 天后到期",
                        "detail": item.title,
                        "item": item,
                    }
                )
                continue

        if item.last_activity_at < stale_before:
            idle = (utcnow() - item.last_activity_at).days
            summary["stale"] += 1
            reminders.append(
                {
                    "kind": "stale",
                    "level": KIND_LEVEL["stale"],
                    "title": f"{item.code} 已 {idle} 天没有更新",
                    "detail": item.title,
                    "item": item,
                }
            )

    order = {"overdue": 0, "due_today": 1, "due_soon": 2, "stale": 3}
    reminders.sort(key=lambda entry: (order[entry["kind"]], entry["item"].due_date or date.max, entry["item"].id))
    filtered = [entry for entry in reminders if kind is None or entry["kind"] == kind]

    return {
        "summary": {"total": len(reminders), **summary},
        "items": filtered[offset : offset + limit],
    }
