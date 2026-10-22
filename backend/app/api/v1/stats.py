"""统计与仪表盘。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access
from app.models import User
from app.schemas.stats import DashboardOut, Overview, TrendPoint
from app.services import stats_service

router = APIRouter(prefix="/stats", tags=["统计"])

ProjectQuery = Annotated[int | None, Query(description="限定项目")]
BUSINESS_MENUS = (
    "inbox",
    "records_projects",
    "records_ledger",
    "records_search",
    "records_board",
    "summary_reports",
    "summary_worklogs",
)


@router.get("/overview", response_model=Overview, summary="总览")
def overview(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
    project_id: ProjectQuery = None,
) -> Overview:
    return stats_service.overview(
        db,
        project_id=project_id,
        data_scope=resolve_data_scope(db, user),
    )


@router.get("/dashboard", response_model=DashboardOut, summary="仪表盘（总览 + 项目汇总）")
def dashboard(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
) -> DashboardOut:
    data_scope = resolve_data_scope(db, user)
    return DashboardOut(
        overview=stats_service.overview(db, data_scope=data_scope),
        projects=stats_service.project_summaries(db, data_scope=data_scope),
    )


@router.get("/trend", response_model=list[TrendPoint], summary="新增与完成趋势")
def trend(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
    days: Annotated[int, Query(ge=7, le=180)] = 30,
    project_id: ProjectQuery = None,
) -> list[TrendPoint]:
    return stats_service.trend(
        db,
        days=days,
        project_id=project_id,
        data_scope=resolve_data_scope(db, user),
    )


@router.get("/workload", response_model=list[dict], summary="成员在办量")
def workload(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
    project_id: ProjectQuery = None,
) -> list[dict]:
    return stats_service.workload(
        db,
        project_id=project_id,
        data_scope=resolve_data_scope(db, user),
    )
