"""工时（人天）的增删改查、汇总与上报清单。

口径只有一个：**人天**。汇总按月份、按人、按项目三个维度切，
上报清单按记录或独立工作内容聚合成「做了什么 + 多少人天」，这是交给领导看的那一份。
"""

import io
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import Select, String, func, select
from sqlalchemy.orm import Session, aliased, selectinload

from app.core.data_scope import (
    DataScope,
    apply_project_scope,
    apply_worklog_scope,
    assignable_dept_ids,
    can_access_user,
    can_access_worklog,
    default_business_dept_id,
)
from app.core.excel import safe_excel_text
from app.models import Dept, Item, Project, User, Worklog
from app.models.enums import WORKLOG_KIND_LABELS, WorklogKind
from app.schemas.ledger.worklog import WorklogCreate, WorklogUpdate
from app.services.ledger import item as item_service

# 明细一次最多导出/列出多少条，和记录导出上限保持一个量级
EXPORT_LIMIT = 5000

USER_SORT = aliased(User)
PROJECT_SORT = aliased(Project)
DEPT_SORT = aliased(Dept)

SORT_FIELDS = {
    "title": Worklog.title,
    "work_date": Worklog.work_date,
    "days": Worklog.days,
    "kind": Worklog.kind,
    "user_name": USER_SORT.display_name,
    "project_name": PROJECT_SORT.name,
    "dept_name": DEPT_SORT.dept_name,
}
SORT_JOINS = {
    "user_name": (USER_SORT, Worklog.user_id == USER_SORT.id),
    "project_name": (PROJECT_SORT, Worklog.project_id == PROJECT_SORT.id),
    "dept_name": (DEPT_SORT, Worklog.dept_id == DEPT_SORT.id),
}
DEFAULT_SORT = "-work_date"


def _work_item_key():
    """记录和独立工时统一成可去重的工作项键。"""
    return func.coalesce(func.cast(Worklog.item_id, String), func.concat("log:", Worklog.id))


@dataclass
class WorklogFilters:
    """报工筛选条件。全部可选，组合即筛选器。"""

    user_id: int | None = None
    item_id: int | None = None
    has_item: bool | None = None
    project_id: int | None = None
    kind: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    month: str | None = None
    sort: str = DEFAULT_SORT


def month_bounds(month: str) -> tuple[date, date]:
    """把 `2026-04` 解析成 [2026-04-01, 2026-04-30]。格式不对就报 400。"""
    try:
        year, mon = (int(part) for part in month.split("-", 1))
        start = date(year, mon, 1)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="月份格式应为 YYYY-MM") from exc
    end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return start, end


def period_bounds(
    date_from: date | None,
    date_to: date | None,
    month: str | None,
) -> tuple[date | None, date | None]:
    """把 month 与显式的起止日期归一到同一对区间。"""
    if month:
        return month_bounds(month)
    return date_from, date_to


def apply_filters(
    stmt: Select,
    filters: WorklogFilters,
    data_scope: DataScope | None = None,
) -> Select:
    """把报工筛选条件套到查询上。"""
    stmt = apply_worklog_scope(stmt, data_scope)
    if filters.user_id is not None:
        stmt = stmt.where(Worklog.user_id == filters.user_id)
    if filters.item_id is not None:
        stmt = stmt.where(Worklog.item_id == filters.item_id)
    if filters.has_item is not None:
        stmt = stmt.where(Worklog.item_id.is_not(None) if filters.has_item else Worklog.item_id.is_(None))
    if filters.project_id is not None:
        stmt = stmt.where(Worklog.project_id == filters.project_id)
    if filters.kind:
        stmt = stmt.where(Worklog.kind == filters.kind)

    start, end = period_bounds(filters.date_from, filters.date_to, filters.month)
    if start is not None:
        stmt = stmt.where(Worklog.work_date >= start)
    if end is not None:
        stmt = stmt.where(Worklog.work_date <= end)
    return stmt


def _base_query(filters: WorklogFilters, data_scope: DataScope | None = None) -> Select:
    """构造带关联加载的报工基础查询。"""
    stmt = select(Worklog).options(selectinload(Worklog.item))
    return apply_filters(stmt, filters, data_scope)


def apply_sort(stmt: Select, sort: str) -> Select:
    """表头排序只接受已知字段，未知值回落到默认的报工日期倒序。"""
    descending = sort.startswith("-")
    key = sort.lstrip("-+")
    column = SORT_FIELDS.get(key, Worklog.work_date)
    join = SORT_JOINS.get(key)
    if join is not None:
        stmt = stmt.outerjoin(*join)
    order = column.desc() if descending else column.asc()
    return stmt.order_by(order, Worklog.id.desc())


def list_worklogs(
    db: Session,
    filters: WorklogFilters,
    page: int = 1,
    page_size: int = 20,
    data_scope: DataScope | None = None,
) -> tuple[list[Worklog], int]:
    """分页查询报工明细。"""
    total = db.execute(
        apply_filters(select(func.count(Worklog.id)), filters, data_scope)
    ).scalar_one()
    stmt = (
        apply_sort(_base_query(filters, data_scope), filters.sort)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(db.execute(stmt).unique().scalars()), total


def fetch_all_worklogs(
    db: Session,
    filters: WorklogFilters,
    limit: int = EXPORT_LIMIT,
    data_scope: DataScope | None = None,
    ids: list[int] | None = None,
) -> list[Worklog]:
    """按筛选条件读取全部报工，供导出使用。"""
    stmt = apply_sort(_base_query(filters, data_scope), filters.sort)
    if ids is not None:
        unique_ids = list(dict.fromkeys(ids))
        if not unique_ids:
            return []
        stmt = stmt.where(Worklog.id.in_(unique_ids))
    stmt = stmt.limit(limit)
    return list(db.execute(stmt).unique().scalars())


def count_all_worklogs(
    db: Session,
    filters: WorklogFilters,
    data_scope: DataScope | None = None,
    ids: list[int] | None = None,
) -> int:
    """统计筛选条件下的报工数量。"""
    stmt = apply_filters(select(func.count(Worklog.id)), filters, data_scope)
    if ids is not None:
        unique_ids = list(dict.fromkeys(ids))
        if not unique_ids:
            return 0
        stmt = stmt.where(Worklog.id.in_(unique_ids))
    return int(db.execute(stmt).scalar_one())


def get_worklog(
    db: Session,
    worklog_id: int,
    data_scope: DataScope | None = None,
) -> Worklog:
    """按 ID 读取报工。"""
    worklog = db.get(Worklog, worklog_id)
    if worklog is None or not can_access_worklog(worklog, data_scope):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="报工记录不存在")
    return worklog


def create_worklog(
    db: Session,
    payload: WorklogCreate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Worklog:
    """新增报工。"""
    item = item_service.get_item(db, payload.item_id, data_scope=data_scope) if payload.item_id else None
    title = (payload.title or (item.title if item else "") or payload.content or "").strip()
    content = (payload.content or title).strip()
    if not title:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写标题")
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写工作内容")

    if (
        item is not None
        and payload.project_id is not None
        and payload.project_id != item.project_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="关联工时的项目必须与记录所属项目一致",
        )
    project_id = payload.project_id if payload.project_id is not None else (item.project_id if item else None)
    project = _get_project(db, project_id, data_scope)
    reporting_user = _ensure_user_in_scope(db, payload.user_id or actor.id, data_scope)
    dept_id = _resolve_worklog_dept_id(
        db,
        actor,
        data_scope,
        payload.dept_id,
        item=item,
        project=project,
        reporting_user=reporting_user,
    )

    data = payload.model_dump()
    data["title"] = title
    data["content"] = content
    data["project_id"] = project_id
    data["user_id"] = reporting_user.id
    data["dept_id"] = dept_id
    worklog = Worklog(**data)
    db.add(worklog)
    db.commit()
    db.refresh(worklog)
    return worklog


def _ensure_user_in_scope(db: Session, user_id: int | None, data_scope: DataScope | None) -> User:
    """禁止把工时报给当前角色数据范围之外的账号。"""
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择报工人")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="报工人不存在")
    if not can_access_user(user, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
    return user


def update_worklog(
    db: Session,
    worklog: Worklog,
    payload: WorklogUpdate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Worklog:
    """更新报工。"""
    data = payload.model_dump(exclude_unset=True)
    if "user_id" in data:
        _ensure_user_in_scope(db, data["user_id"], data_scope)
    if "title" in data:
        title = (data["title"] or "").strip()
        if not title:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写标题")
        data["title"] = title
    if "content" in data:
        content = (data["content"] or "").strip()
        if not content:
            content = data.get("title") or worklog.title
        data["content"] = content
    if "project_id" in data and data["project_id"] != worklog.project_id:
        if worklog.item_id is not None:
            item = db.get(Item, worklog.item_id)
            if item is not None and data["project_id"] != item.project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="关联工时的项目必须与记录所属项目一致",
                )
        _get_project(db, data["project_id"], data_scope)
    if "dept_id" in data:
        data["dept_id"] = _validate_dept_id(db, actor, data_scope, data["dept_id"])
    for field_name, value in data.items():
        setattr(worklog, field_name, value)
    db.commit()
    db.refresh(worklog)
    return worklog


def _get_project(db: Session, project_id: int | None, data_scope: DataScope | None) -> Project | None:
    """读取并校验报工关联项目。"""
    if project_id is None:
        return None
    stmt = apply_project_scope(
        select(Project).where(Project.id == project_id, Project.status == "active"),
        data_scope,
    )
    project = db.execute(stmt).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")
    return project


def _resolve_worklog_dept_id(
    db: Session,
    actor: User,
    data_scope: DataScope | None,
    preferred_dept_id: int | None,
    *,
    item: Item | None,
    project: Project | None,
    reporting_user: User,
) -> int:
    """按记录项目或显式部门确定报工归属。"""
    if data_scope is None or data_scope.unrestricted:
        dept_id = (
            preferred_dept_id
            or (item.dept_id if item else None)
            or (project.dept_id if project else None)
            or reporting_user.dept_id
            or actor.dept_id
            or _first_active_dept_id(db)
        )
    else:
        allowed_ids = assignable_dept_ids(db, actor, data_scope)
        if preferred_dept_id is not None and preferred_dept_id not in allowed_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
        candidates = [
            preferred_dept_id,
            item.dept_id if item else None,
            project.dept_id if project else None,
            reporting_user.dept_id,
            actor.dept_id,
        ]
        dept_id = next((entry for entry in candidates if entry in allowed_ids), None)
        if dept_id is None:
            dept_id = default_business_dept_id(db, actor, data_scope)
    if dept_id is None:
        if data_scope is not None and not data_scope.unrestricted:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有可用的数据归属部门")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    return dept_id


def _validate_dept_id(
    db: Session,
    actor: User,
    data_scope: DataScope | None,
    dept_id: int | None,
) -> int:
    """校验报工部门存在且启用。"""
    if dept_id is None:
        if data_scope is None:
            resolved = actor.dept_id or _first_active_dept_id(db)
        else:
            resolved = default_business_dept_id(db, actor, data_scope)
    else:
        resolved = dept_id
    if resolved is None:
        if data_scope is not None and not data_scope.unrestricted:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有可用的数据归属部门")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    if data_scope is not None and resolved not in assignable_dept_ids(db, actor, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
    return resolved


def _first_active_dept_id(db: Session) -> int | None:
    """返回第一个启用部门编号。"""
    return db.execute(
        select(Dept.id).where(Dept.status == "0").order_by(Dept.id).limit(1)
    ).scalar_one_or_none()


def delete_worklog(db: Session, worklog: Worklog) -> None:
    """删除报工。"""
    db.delete(worklog)
    db.commit()


def batch_delete_worklogs(
    db: Session,
    worklog_ids: list[int],
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """批量删除报工。"""
    unique_ids = list(dict.fromkeys(worklog_ids))
    stmt = apply_worklog_scope(select(Worklog).where(Worklog.id.in_(unique_ids)), data_scope)
    found = list(db.execute(stmt).scalars())
    missing = sorted(set(unique_ids) - {worklog.id for worklog in found})
    for worklog in found:
        db.delete(worklog)
    db.commit()
    return len(found), missing


def _round(value: object) -> float:
    """把工时四舍五入到两位小数。"""
    return float(round(Decimal(str(value or 0)), 2))


def _group_rows(
    db: Session,
    filters: WorklogFilters,
    label_expr,
    key_expr,
    data_scope: DataScope | None = None,
) -> list[dict]:
    """按某个维度汇总：合计人天、报工笔数、涉及记录数。"""
    stmt = apply_filters(
        select(
            key_expr.label("key"),
            label_expr.label("label"),
            func.coalesce(func.sum(Worklog.days), 0).label("days"),
            func.count(Worklog.id).label("count"),
            func.count(func.distinct(_work_item_key())).label("item_count"),
        ),
        filters,
        data_scope,
    ).group_by(key_expr, label_expr)
    rows = db.execute(stmt).all()
    return [
        {
            "key": str(row.key) if row.key is not None else "",
            "label": row.label or "未归类",
            "days": _round(row.days),
            "count": int(row.count),
            "item_count": int(row.item_count),
        }
        for row in rows
    ]


def summarize_worklogs(
    db: Session,
    filters: WorklogFilters,
    data_scope: DataScope | None = None,
) -> dict:
    """按月份 / 按人 / 按项目三个维度汇总。"""
    total_days = db.execute(
        apply_filters(select(func.coalesce(func.sum(Worklog.days), 0)), filters, data_scope)
    ).scalar_one()
    total_count = db.execute(
        apply_filters(select(func.count(Worklog.id)), filters, data_scope)
    ).scalar_one()
    # 关联记录按记录去重；独立工时没有记录 ID，就按每条报工算一个工作项。
    work_item_key = _work_item_key()
    item_count = db.execute(
        apply_filters(select(func.count(func.distinct(work_item_key))), filters, data_scope)
    ).scalar_one()

    month_expr = func.to_char(Worklog.work_date, "YYYY-MM")
    by_month = _group_rows(db, filters, month_expr, month_expr, data_scope)
    for row in by_month:
        row["label"] = _month_label(row["key"])
    by_month.sort(key=lambda row: row["key"], reverse=True)

    user_stmt = (
        select(
            Worklog.user_id.label("key"),
            func.coalesce(User.display_name, "未指派").label("label"),
            func.coalesce(func.sum(Worklog.days), 0).label("days"),
            func.count(Worklog.id).label("count"),
            func.count(func.distinct(work_item_key)).label("item_count"),
        )
        .select_from(Worklog)
        .outerjoin(User, User.id == Worklog.user_id)
    )
    user_stmt = apply_filters(user_stmt, filters, data_scope).group_by(
        Worklog.user_id, User.display_name
    )
    by_user = sorted(
        (
            {
                "key": str(row.key) if row.key is not None else "",
                "label": row.label or "未指派",
                "days": _round(row.days),
                "count": int(row.count),
                "item_count": int(row.item_count),
            }
            for row in db.execute(user_stmt).all()
        ),
        key=lambda row: row["days"],
        reverse=True,
    )

    project_stmt = (
        select(
            Worklog.project_id.label("key"),
            func.coalesce(Project.name, "未归类").label("label"),
            func.coalesce(func.sum(Worklog.days), 0).label("days"),
            func.count(Worklog.id).label("count"),
            func.count(func.distinct(work_item_key)).label("item_count"),
        )
        .select_from(Worklog)
        .outerjoin(Project, Project.id == Worklog.project_id)
    )
    project_stmt = apply_filters(project_stmt, filters, data_scope).group_by(
        Worklog.project_id, Project.name
    )
    by_project = sorted(
        (
            {
                "key": str(row.key) if row.key is not None else "",
                "label": row.label or "未归类",
                "days": _round(row.days),
                "count": int(row.count),
                "item_count": int(row.item_count),
            }
            for row in db.execute(project_stmt).all()
        ),
        key=lambda row: row["days"],
        reverse=True,
    )

    return {
        "total_days": _round(total_days),
        "total_count": int(total_count),
        "item_count": int(item_count),
        "by_month": by_month,
        "by_user": by_user,
        "by_project": by_project,
    }


def _month_label(value: str) -> str:
    """2026-04 → 2026年4月。"""
    try:
        year, mon = value.split("-")
        return f"{year}年{int(mon)}月"
    except (ValueError, AttributeError):
        return value


def build_worklog_report(
    db: Session,
    filters: WorklogFilters,
    start: date | None = None,
    end: date | None = None,
    title: str | None = None,
    data_scope: DataScope | None = None,
    ids: list[int] | None = None,
) -> dict:
    """生成上报清单：按人分组、组内按记录聚合成「做了什么 + 多少人天」。"""
    worklogs = fetch_all_worklogs(db, filters, data_scope=data_scope, ids=ids)
    if not worklogs:
        return {
            "start": start,
            "end": end,
            "total_days": 0.0,
            "total_items": 0,
            "groups": [],
            "text": "本区间没有报工记录。",
        }

    grouped: dict[int | None, dict] = {}
    for worklog in worklogs:
        person = grouped.setdefault(
            worklog.user_id,
            {"user": worklog.user, "days": Decimal("0"), "entries": {}},
        )
        person["days"] += worklog.days
        entry_key = worklog.item_id if worklog.item_id is not None else f"log:{worklog.id}"
        entry = person["entries"].setdefault(
            entry_key,
            {
                "item_id": worklog.item_id,
                "code": worklog.item_code,
                "title": worklog.title,
                "project_name": worklog.project_name,
                "days": Decimal("0"),
                "worklog_count": 0,
                "last_work_date": worklog.work_date,
                "worklogs": [],
            },
        )
        entry["days"] += worklog.days
        entry["worklog_count"] += 1
        entry["last_work_date"] = max(entry["last_work_date"], worklog.work_date)
        entry["worklogs"].append(worklog)

    groups = []
    for person in grouped.values():
        entries = sorted(person["entries"].values(), key=lambda item: item["last_work_date"], reverse=True)
        for entry in entries:
            entry["worklogs"].sort(key=lambda worklog: (worklog.work_date, worklog.id), reverse=True)
        groups.append(
            {
                "user": person["user"],
                "days": _round(person["days"]),
                "entries": [
                    {**entry, "days": _round(entry["days"])}
                    for entry in entries
                ],
            }
        )
    groups.sort(key=lambda group: group["days"], reverse=True)

    total_days = _round(sum((group["days"] for group in groups), 0))
    total_items = len({worklog.item_id if worklog.item_id is not None else f"log:{worklog.id}" for worklog in worklogs})
    return {
        "start": start,
        "end": end,
        "total_days": total_days,
        "total_items": total_items,
        "groups": groups,
        "text": render_report_text(groups, total_days, start, end, title),
    }


def render_report_text(
    groups: list[dict],
    total_days: float,
    start: date | None,
    end: date | None,
    title: str | None = None,
) -> str:
    """把上报清单渲染成可直接复制的 Markdown。"""
    heading = title or (f"{_month_label(start.strftime('%Y-%m'))}工时上报" if start else "工时上报")
    lines = [f"# {heading}", ""]
    if start and end:
        lines.append(f"统计区间：{start} ~ {end}，合计 {total_days} 人天。")
    else:
        lines.append(f"合计 {total_days} 人天。")
    lines.append("")

    for group in groups:
        name = group["user"].display_name if group["user"] else "未指派"
        lines.append(f"## {name}（{group['days']} 人天）")
        for index, entry in enumerate(group["entries"], start=1):
            project = f"〔{entry['project_name']}〕" if entry["project_name"] else ""
            code = f"，{entry['code']}" if entry["code"] else ""
            lines.append(f"{index}、{project}{entry['title']}（{entry['days']} 人天{code}）")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# (表头, 取值函数)
EXPORT_COLUMNS = [
    ("报工日期", lambda log: log.work_date),
    ("月份", lambda log: log.work_date.strftime("%Y-%m")),
    ("报工人", lambda log: log.user.display_name if log.user else ""),
    ("记录编号", lambda log: log.item_code),
    ("标题", lambda log: log.title),
    ("工作内容", lambda log: log.content),
    ("项目", lambda log: log.project_name or "未归类"),
    ("归属部门", lambda log: log.dept_name or ""),
    ("人天", lambda log: float(log.days)),
    ("类别", lambda log: WORKLOG_KIND_LABELS.get(log.kind, log.kind)),
    ("说明", lambda log: log.note or ""),
]

EXPORT_COLUMN_WIDTHS = [12, 10, 12, 14, 36, 46, 18, 16, 8, 12, 30]

EXPORT_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)

def to_xlsx(worklogs: list[Worklog]) -> bytes:
    """生成可继续排序、筛选和二次加工的 Excel 工作簿。"""
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "工时明细"
    worksheet.freeze_panes = "A2"
    worksheet.sheet_view.showGridLines = False

    header_fill = PatternFill("solid", fgColor="2563EB")
    header_font = Font(color="FFFFFF", bold=True)
    header_alignment = Alignment(horizontal="center", vertical="center")

    worksheet.append([header for header, _getter in EXPORT_COLUMNS])
    for index, width in enumerate(EXPORT_COLUMN_WIDTHS, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = width
        cell = worksheet.cell(row=1, column=index)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = EXPORT_BORDER

    for worklog in worklogs:
        worksheet.append([safe_excel_text(getter(worklog)) for _header, getter in EXPORT_COLUMNS])

    for row in worksheet.iter_rows(min_row=2):
        for index, cell in enumerate(row, start=1):
            cell.alignment = Alignment(vertical="top", wrap_text=index in {5, 6, 7, 10})
            cell.border = EXPORT_BORDER
            if index == 1:
                cell.number_format = "yyyy-mm-dd"
            elif index == 8:
                cell.number_format = "0.##"

    worksheet.auto_filter.ref = worksheet.dimensions

    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def xlsx_filename(prefix: str = "worklog") -> str:
    """生成报工导出文件名。"""
    return f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M')}.xlsx"


__all__ = [
    "EXPORT_LIMIT",
    "WorklogFilters",
    "WorklogKind",
    "create_worklog",
    "delete_worklog",
    "build_worklog_report",
    "count_all_worklogs",
    "fetch_all_worklogs",
    "get_worklog",
    "list_worklogs",
    "month_bounds",
    "period_bounds",
    "summarize_worklogs",
    "to_xlsx",
    "update_worklog",
    "xlsx_filename",
]
