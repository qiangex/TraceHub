"""记录看板聚合。"""

from dataclasses import replace

from sqlalchemy.orm import Session

from app.core.data_scope import DataScope
from app.models import Item, ItemPriority, ItemStatus
from app.models.enums import ITEM_PRIORITY_LABELS, ITEM_STATUS_LABELS
from app.services.ledger.item.query import ItemFilters, list_items


def _bucket_key(item: Item, group_by: str) -> tuple[str, str]:
    """返回 (分组键, 展示名)。"""
    if group_by == "assignee":
        if item.assignee_id:
            return str(item.assignee_id), item.assignee.display_name if item.assignee else "未知成员"
        return "unassigned", "未指派"
    if group_by == "priority":
        return item.priority, ITEM_PRIORITY_LABELS.get(item.priority, item.priority)
    if group_by == "project":
        if item.project_id:
            return str(item.project_id), item.project.name if item.project else "未知项目"
        return "none", "未归类"
    return item.status, ITEM_STATUS_LABELS.get(item.status, item.status)


def build_board_columns(items: list[Item], group_by: str = "status") -> list[dict]:
    """把记录分组为看板列。空分组也保留，避免看板列忽隐忽现。"""
    empty_buckets: dict[str, str] = {}
    if group_by == "status":
        empty_buckets = {status: ITEM_STATUS_LABELS[status] for status in ItemStatus}
    elif group_by == "priority":
        empty_buckets = {priority: ITEM_PRIORITY_LABELS[priority] for priority in ItemPriority}

    buckets: dict[str, dict] = {key: {"key": key, "label": label, "items": []} for key, label in empty_buckets.items()}
    for item in items:
        key, label = _bucket_key(item, group_by)
        buckets.setdefault(key, {"key": key, "label": label, "items": []})
        buckets[key]["items"].append(item)
    return list(buckets.values())


def build_paged_board_columns(
    db: Session,
    filters: ItemFilters,
    page: int,
    page_size: int,
    data_scope: DataScope | None = None,
) -> list[dict]:
    """按状态列分别取一页，返回每列真实总数。

    每列单独查询，避免某一列记录过多时把其他列挤出全局上限。
    """
    statuses = list(dict.fromkeys(filters.status or [status.value for status in ItemStatus]))
    columns = []
    for status_key in statuses:
        items, total = list_items(
            db,
            replace(filters, status=[status_key]),
            page=page,
            page_size=page_size,
            data_scope=data_scope,
        )
        columns.append(
            {
                "key": status_key,
                "label": ITEM_STATUS_LABELS.get(status_key, status_key),
                "total": total,
                "items": items,
            }
        )
    return columns
