"""工时（人天）报工接口。"""

from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from fastapi.responses import Response

from app.core.deps import CurrentUser, DbSession, WriterUser
from app.schemas.common import Page
from app.schemas.worklog import (
    WorklogCreate,
    WorklogOut,
    WorklogReportOut,
    WorklogSummaryOut,
    WorklogUpdate,
)
from app.services import worklog_service
from app.services.worklog_service import WorklogFilters

router = APIRouter(prefix="/worklogs", tags=["工时"])


def worklog_filters(
    user_id: Annotated[int | None, Query(description="报工人")] = None,
    item_id: Annotated[int | None, Query(description="记录 ID")] = None,
    project_id: Annotated[int | None, Query(description="项目 ID")] = None,
    kind: Annotated[str | None, Query(description="actual 实际报工 / adjust 事后调整")] = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$", description="月份，如 2026-04")] = None,
    date_from: Annotated[date | None, Query(description="报工日期不早于")] = None,
    date_to: Annotated[date | None, Query(description="报工日期不晚于")] = None,
) -> WorklogFilters:
    """报工筛选条件，任意组合；month 与 date_from/date_to 二选一，优先 month。"""
    return WorklogFilters(
        user_id=user_id,
        item_id=item_id,
        project_id=project_id,
        kind=kind,
        month=month,
        date_from=date_from,
        date_to=date_to,
    )


FiltersDep = Annotated[WorklogFilters, Depends(worklog_filters)]
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("", response_model=Page[WorklogOut], summary="报工明细")
def list_worklogs(
    db: DbSession,
    _: CurrentUser,
    filters: FiltersDep,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    worklogs, total = worklog_service.list_worklogs(db, filters, page=page, page_size=page_size)
    return Page[WorklogOut](
        items=[WorklogOut.model_validate(worklog) for worklog in worklogs],
        total=total,
        page=page,
        page_size=page_size,
    )


# 注意：静态路径必须声明在 /{worklog_id} 之前，否则会被当成 ID 解析。
@router.get("/summary", response_model=WorklogSummaryOut, summary="按月份 / 人 / 项目汇总")
def worklog_summary(db: DbSession, _: CurrentUser, filters: FiltersDep):
    return WorklogSummaryOut.model_validate(worklog_service.summary(db, filters))


@router.get("/report", response_model=WorklogReportOut, summary="生成上报清单")
def worklog_report(
    db: DbSession,
    _: CurrentUser,
    filters: FiltersDep,
    title: Annotated[str | None, Query(description="清单标题，不传按月份自动生成")] = None,
):
    start, end = worklog_service.period_bounds(filters.date_from, filters.date_to, filters.month)
    return WorklogReportOut.model_validate(worklog_service.report(db, filters, start=start, end=end, title=title))


@router.get("/export", summary="导出报工 CSV")
def export_worklogs(db: DbSession, _: CurrentUser, filters: FiltersDep) -> Response:
    worklogs = worklog_service.fetch_all(db, filters)
    name = worklog_service.csv_filename()
    return Response(
        content=worklog_service.to_csv(worklogs),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename=\"worklog.csv\"; filename*=UTF-8''{quote(name)}",
            "X-Total-Count": str(len(worklogs)),
        },
    )


@router.post("", response_model=WorklogOut, status_code=http_status.HTTP_201_CREATED, summary="新增报工")
def create_worklog(payload: WorklogCreate, db: DbSession, actor: WriterUser):
    return WorklogOut.model_validate(worklog_service.create_worklog(db, payload, actor))


@router.patch("/{worklog_id}", response_model=WorklogOut, summary="修改报工")
def update_worklog(worklog_id: int, payload: WorklogUpdate, db: DbSession, actor: WriterUser):
    worklog = worklog_service.get_worklog(db, worklog_id)
    return WorklogOut.model_validate(worklog_service.update_worklog(db, worklog, payload, actor))


@router.delete("/{worklog_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除报工")
def delete_worklog(worklog_id: int, db: DbSession, _: WriterUser) -> None:
    worklog_service.delete_worklog(db, worklog_service.get_worklog(db, worklog_id))
