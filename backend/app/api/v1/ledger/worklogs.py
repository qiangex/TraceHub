"""工时（人天）报工接口。"""

from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from fastapi.responses import Response

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_WORKLOG_ADD,
    PERM_WORKLOG_EDIT,
    PERM_WORKLOG_REMOVE,
    has_any_menu_access,
)
from app.models import User
from app.schemas.common import Page
from app.schemas.ledger.worklog import (
    WorklogBatchDeleteRequest,
    WorklogBatchDeleteResult,
    WorklogCreate,
    WorklogOut,
    WorklogReportOut,
    WorklogSummaryOut,
    WorklogUpdate,
)
from app.services.ledger import worklog as worklog_service
from app.services.ledger.worklog import WorklogFilters
from app.services.library import link as link_service

router = APIRouter(prefix="/ledger/worklogs", tags=["工时"])

WORKLOG_READ_MENUS = (
    "summary_worklogs",
    "summary_reports",
    "ledger_items",
    "ledger_board",
    "search",
    "inbox",
)
WORKLOG_WRITE_MENUS = ("summary_worklogs", "ledger_items", "ledger_board", "inbox")
WORKLOG_ITEM_READ_MENUS = (*WORKLOG_READ_MENUS, "library_documents")


def get_worklog_filters(
    user_id: Annotated[int | None, Query(description="报工人")] = None,
    item_id: Annotated[int | None, Query(description="记录 ID")] = None,
    has_item: Annotated[bool | None, Query(description="true 已关联记录 / false 未关联记录")] = None,
    project_id: Annotated[int | None, Query(description="项目 ID")] = None,
    kind: Annotated[str | None, Query(description="actual 实际报工 / adjust 事后调整")] = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$", description="月份，如 2026-04")] = None,
    date_from: Annotated[date | None, Query(description="报工日期不早于")] = None,
    date_to: Annotated[date | None, Query(description="报工日期不晚于")] = None,
    sort: Annotated[str, Query(description="排序字段，前缀 - 表示倒序")] = "-work_date",
) -> WorklogFilters:
    """报工筛选条件，任意组合；month 与 date_from/date_to 二选一，优先 month。"""
    return WorklogFilters(
        user_id=user_id,
        item_id=item_id,
        has_item=has_item,
        project_id=project_id,
        kind=kind,
        month=month,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
    )


FiltersDep = Annotated[WorklogFilters, Depends(get_worklog_filters)]
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("", response_model=Page[WorklogOut], summary="报工明细")
def list_worklogs(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*WORKLOG_ITEM_READ_MENUS))],
    filters: FiltersDep,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    """报工明细。"""
    data_scope = resolve_data_scope(db, user)
    if not has_any_menu_access(db, user, WORKLOG_READ_MENUS):
        if filters.item_id is None:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="资料库读者只能查看关联记录的工时",
            )
        link_service.get_linked_item(db, filters.item_id, data_scope)
    worklogs, total = worklog_service.list_worklogs(
        db,
        filters,
        page=page,
        page_size=page_size,
        data_scope=data_scope,
    )
    return Page[WorklogOut](
        items=[WorklogOut.model_validate(worklog) for worklog in worklogs],
        total=total,
        page=page,
        page_size=page_size,
    )


# 注意：静态路径必须声明在 /{worklog_id} 之前，否则会被当成 ID 解析。
@router.get("/summary", response_model=WorklogSummaryOut, summary="按月份 / 人 / 项目汇总")
def summarize_worklogs(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*WORKLOG_READ_MENUS))],
    filters: FiltersDep,
):
    """按月份 / 人 / 项目汇总。"""
    return WorklogSummaryOut.model_validate(
        worklog_service.summarize_worklogs(db, filters, data_scope=resolve_data_scope(db, user))
    )


@router.get("/report", response_model=WorklogReportOut, summary="生成上报清单")
def build_worklog_report(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*WORKLOG_READ_MENUS))],
    filters: FiltersDep,
    title: Annotated[str | None, Query(description="清单标题，不传按月份自动生成")] = None,
    ids: Annotated[list[int] | None, Query(description="只上报勾选的报工 ID")] = None,
):
    """生成上报清单。"""
    start, end = worklog_service.period_bounds(filters.date_from, filters.date_to, filters.month)
    return WorklogReportOut.model_validate(
        worklog_service.build_worklog_report(
            db,
            filters,
            start=start,
            end=end,
            title=title,
            data_scope=resolve_data_scope(db, user),
            ids=ids,
        )
    )


@router.get("/export", summary="导出报工 Excel")
def export_worklogs(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*WORKLOG_READ_MENUS))],
    filters: FiltersDep,
) -> Response:
    """导出报工 Excel。"""
    data_scope = resolve_data_scope(db, user)
    total = worklog_service.count_all_worklogs(db, filters, data_scope=data_scope)
    worklogs = worklog_service.fetch_all_worklogs(db, filters, data_scope=data_scope)
    name = worklog_service.xlsx_filename()
    return Response(
        content=worklog_service.to_xlsx(worklogs),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=\"worklog.xlsx\"; filename*=UTF-8''{quote(name)}",
            "X-Total-Count": str(total),
            "X-Truncated": str(total > len(worklogs)).lower(),
        },
    )


@router.post("", response_model=WorklogOut, status_code=http_status.HTTP_201_CREATED, summary="新增报工")
def create_worklog(
    payload: WorklogCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_WORKLOG_ADD, *WORKLOG_WRITE_MENUS))],
):
    """新增报工。"""
    return WorklogOut.model_validate(
        worklog_service.create_worklog(
            db,
            payload,
            actor,
            data_scope=resolve_data_scope(db, actor),
        )
    )


@router.post("/batch-delete", response_model=WorklogBatchDeleteResult, summary="批量删除报工")
def batch_delete_worklogs(
    payload: WorklogBatchDeleteRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_WORKLOG_REMOVE, *WORKLOG_WRITE_MENUS))],
):
    """批量删除报工。"""
    deleted, missing = worklog_service.batch_delete_worklogs(
        db,
        payload.ids,
        data_scope=resolve_data_scope(db, actor),
    )
    return WorklogBatchDeleteResult(deleted=deleted, missing=missing)


@router.patch("/{worklog_id}", response_model=WorklogOut, summary="修改报工")
def update_worklog(
    worklog_id: int,
    payload: WorklogUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_WORKLOG_EDIT, *WORKLOG_WRITE_MENUS))],
):
    """修改报工。"""
    data_scope = resolve_data_scope(db, actor)
    worklog = worklog_service.get_worklog(db, worklog_id, data_scope=data_scope)
    return WorklogOut.model_validate(
        worklog_service.update_worklog(db, worklog, payload, actor, data_scope=data_scope)
    )


@router.delete("/{worklog_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除报工")
def delete_worklog(
    worklog_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_WORKLOG_REMOVE, *WORKLOG_WRITE_MENUS))],
) -> None:
    """删除报工。"""
    data_scope = resolve_data_scope(db, actor)
    worklog_service.delete_worklog(
        db,
        worklog_service.get_worklog(db, worklog_id, data_scope=data_scope),
    )
