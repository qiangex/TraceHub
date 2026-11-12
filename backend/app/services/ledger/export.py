"""记录导出为 Excel。

使用 openpyxl 直接生成 xlsx：日期保留为 Excel 日期类型，表头冻结并带筛选，
比 CSV 更适合用户继续排序、统计和二次加工。
"""

import io
from collections.abc import Callable, Iterable
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope
from app.core.excel import safe_excel_text
from app.models import Item
from app.models.enums import ITEM_PRIORITY_LABELS, ITEM_STATUS_LABELS, ITEM_TYPE_LABELS
from app.services.ledger.item import ItemFilters, apply_filters, apply_sort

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
    ("优先级", lambda item: ITEM_PRIORITY_LABELS.get(item.priority, item.priority)),
    ("截止日期", lambda item: item.due_date),
    ("完成时间", lambda item: item.completed_at),
    ("标签", lambda item: " ".join(tag.name for tag in item.tags)),
    ("来源", lambda item: item.source or ""),
    ("创建时间", lambda item: item.created_at),
    ("最后更新", lambda item: item.last_activity_at),
]

COLUMN_WIDTHS = [12, 10, 42, 56, 18, 12, 12, 10, 10, 14, 18, 18, 24, 18, 18]

TABLE_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)


def _cell_value(value: object) -> object:
    """日期写成 Excel 原生日期，其余保持文本。"""
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return value
    return safe_excel_text(value)


def fetch_items(
    db: Session,
    filters: ItemFilters,
    limit: int = EXPORT_LIMIT,
    data_scope: DataScope | None = None,
) -> list[Item]:
    """按当前筛选条件取记录（不分页）。

    项目 / 负责人 / 提出人是 lazy="joined"，标签在这里显式批量加载，导出时不会触发 N+1。
    """
    stmt = apply_filters(select(Item), filters, data_scope=data_scope)
    stmt = apply_sort(stmt, filters.sort)
    stmt = stmt.options(selectinload(Item.tags))
    stmt = stmt.limit(limit)
    return list(db.execute(stmt).unique().scalars())


def count_items(
    db: Session,
    filters: ItemFilters,
    data_scope: DataScope | None = None,
) -> int:
    """返回当前筛选条件下的完整记录数，用于导出截断提示。"""
    stmt = apply_filters(select(func.count(Item.id.distinct())).select_from(Item), filters, data_scope=data_scope)
    return int(db.execute(stmt).scalar_one())


def to_xlsx(items: Iterable[Item]) -> bytes:
    """生成 Excel 工作簿字节流。"""
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "记录台账"
    worksheet.freeze_panes = "A2"
    worksheet.sheet_view.showGridLines = False

    header_fill = PatternFill("solid", fgColor="2563EB")
    header_font = Font(color="FFFFFF", bold=True)
    header_alignment = Alignment(horizontal="center", vertical="center")

    headers = [header for header, _getter in COLUMNS]
    worksheet.append(headers)
    for index, width in enumerate(COLUMN_WIDTHS, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = width
        cell = worksheet.cell(row=1, column=index)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = TABLE_BORDER

    for item in items:
        worksheet.append([_cell_value(getter(item)) for _header, getter in COLUMNS])

    for row in worksheet.iter_rows(min_row=2):
        for index, cell in enumerate(row, start=1):
            cell.alignment = Alignment(vertical="top", wrap_text=index in {4, 12, 13, 14})
            cell.border = TABLE_BORDER
            if index in {10} and isinstance(cell.value, date) and not isinstance(cell.value, datetime):
                cell.number_format = "yyyy-mm-dd"
            elif index in {11, 15, 16} and isinstance(cell.value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm"

    worksheet.auto_filter.ref = worksheet.dimensions

    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def filename(prefix: str = "tracehub") -> str:
    """生成导出文件名。"""
    return f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M')}.xlsx"
