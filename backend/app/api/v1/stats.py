"""统计与仪表盘。"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.schemas.stats import DashboardOut, Overview, TrendPoint
from app.services import stats_service

router = APIRouter(prefix="/stats", tags=["统计"])

ProjectQuery = Annotated[int | None, Query(description="限定项目")]


@router.get("/overview", response_model=Overview, summary="总览")
def overview(db: DbSession, _: CurrentUser, project_id: ProjectQuery = None) -> Overview:
    return stats_service.overview(db, project_id=project_id)


@router.get("/dashboard", response_model=DashboardOut, summary="仪表盘（总览 + 项目汇总）")
def dashboard(db: DbSession, _: CurrentUser) -> DashboardOut:
    return DashboardOut(overview=stats_service.overview(db), projects=stats_service.project_summaries(db))


@router.get("/trend", response_model=list[TrendPoint], summary="新增与完成趋势")
def trend(
    db: DbSession,
    _: CurrentUser,
    days: Annotated[int, Query(ge=7, le=180)] = 30,
    project_id: ProjectQuery = None,
) -> list[TrendPoint]:
    return stats_service.trend(db, days=days, project_id=project_id)


@router.get("/workload", response_model=list[dict], summary="成员在办量")
def workload(db: DbSession, _: CurrentUser, project_id: ProjectQuery = None) -> list[dict]:
    return stats_service.workload(db, project_id=project_id)
