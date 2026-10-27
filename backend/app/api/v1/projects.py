"""项目管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.data_scope import resolve_data_scope
from app.core.deps import CurrentUser, DbSession, require_menu_access
from app.models import User
from app.schemas.project import ProjectCreate, ProjectOut, ProjectSummary, ProjectUpdate
from app.services import project_service, stats_service

router = APIRouter(prefix="/projects", tags=["项目"])

BUSINESS_MENUS = (
    "inbox",
    "records_projects",
    "records_ledger",
    "records_search",
    "records_board",
    "summary_reports",
    "summary_worklogs",
    "repositories_manage",
    "repositories_commits",
    "repositories_status",
)


@router.get("", response_model=list[ProjectOut], summary="项目列表")
def list_projects(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
) -> list[ProjectOut]:
    return [
        ProjectOut.model_validate(project)
        for project in project_service.list_projects(db, data_scope=resolve_data_scope(db, user))
    ]


@router.get("/summary", response_model=list[ProjectSummary], summary="项目维度汇总")
def project_summary(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
) -> list[ProjectSummary]:
    return [
        ProjectSummary(**row)
        for row in stats_service.project_summaries(
            db,
            data_scope=resolve_data_scope(db, user),
        )
    ]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED, summary="新建项目")
def create_project(
    payload: ProjectCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("records_projects"))],
    actor: CurrentUser,
) -> ProjectOut:
    return ProjectOut.model_validate(
        project_service.create_project(
            db,
            payload,
            actor,
            data_scope=resolve_data_scope(db, actor),
        )
    )


@router.patch("/{project_id}", response_model=ProjectOut, summary="更新项目")
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("records_projects"))],
    actor: CurrentUser,
) -> ProjectOut:
    data_scope = resolve_data_scope(db, actor)
    project = project_service.get_project(db, project_id, data_scope=data_scope)
    return ProjectOut.model_validate(
        project_service.update_project(
            db,
            project,
            payload,
            actor,
            data_scope=data_scope,
        )
    )


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除项目")
def delete_project(
    project_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("records_projects"))],
    actor: CurrentUser,
) -> None:
    project_service.delete_project(
        db,
        project_service.get_project(db, project_id, data_scope=resolve_data_scope(db, actor)),
    )
