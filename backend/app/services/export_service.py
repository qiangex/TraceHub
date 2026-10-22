"""记录导出。

只做 CSV：Excel 能直接打开，不引入额外依赖，也不用维护 xlsx 模板。
输出带 UTF-8 BOM，否则 Excel 在中文 Windows 上会显示成乱码。
"""

import csv
import io
from collections.abc import Callable, Iterable
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope
from app.models import Item
from app.models.enums import ITEM_STATUS_LABELS, ITEM_TYPE_LABELS, PRIORITY_LABELS
from app.services.item_service import ItemFilters, apply_filters, apply_sort

# 导出上限。再大就该走归档，而不是点一下按钮。
EXPORT_LIMIT = 5000

# (表头, 取值函数)
COLUMNS: list[tuple[str, Callable[[Item], object]]] = [
    ("编号", lambda item: item.code),
    ("类型", lambda item: ITEM_TYPE_LABELS.get(item.type, item.type)),
    ("标题", lambda item: item.title),
    ("描述", lambda item: item.description or ""),
    ("项目", lambda item: item.project.name if item.project else "未归类"),
    ("负责人", lambda item: item.assignee.display_name if item.assignee else ""),
    ("提出人", lambda item: item.reporter.display_name if item.reporter else ""),
    ("状态", lambda item: ITEM_STATUS_LABELS.get(item.status, item.status)),
    ("优先级", lambda item: PRIORITY_LABELS.get(item.priority, item.priority)),
    ("截止日期", lambda item: _as_text(item.due_date)),
    ("完成时间", lambda item: _as_text(item.completed_at)),
    ("标签", lambda item: " ".join(tag.name for tag in item.tags)),
    ("来源", lambda item: item.source or ""),
    ("外部编号", lambda item: item.external_ref or ""),
    ("创建时间", lambda item: _as_text(item.created_at)),
    ("最后更新", lambda item: _as_text(item.last_activity_at)),
]


def _as_text(value: date | datetime | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return value.isoformat()


def fetch_items(
    db: Session,
    filters: ItemFilters,
    limit: int = EXPORT_LIMIT,
    data_scope: DataScope | None = None,
) -> list[Item]:
    """按当前筛选条件取记录（不分页）。

    项目 / 负责人 / 提出人是 lazy="joined"，标签是 lazy="selectin"，导出时不会触发 N+1。
    """
    stmt = apply_filters(select(Item), filters, data_scope=data_scope)
    stmt = apply_sort(stmt, filters.sort)
    stmt = stmt.limit(limit)
    return list(db.execute(stmt).unique().scalars())


def to_csv(items: Iterable[Item]) -> bytes:
    """生成 CSV 字节流。用 \\r\\n 换行以兼容 Excel。"""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow([header for header, _getter in COLUMNS])
    for item in items:
        writer.writerow([str(getter(item)) for _header, getter in COLUMNS])
    return buffer.getvalue().encode("utf-8-sig")


def filename(prefix: str = "tracehub") -> str:
    return f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M')}.csv"
