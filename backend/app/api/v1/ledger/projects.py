"""项目管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_PROJECT_ADD, PERM_PROJECT_EDIT, PERM_PROJECT_REMOVE
from app.models import User
from app.schemas.ledger.project import ProjectCreate, ProjectOut, ProjectSummary, ProjectUpdate
from app.services.ledger import project as project_service

router = APIRouter(prefix="/ledger/projects", tags=["项目"])

BUSINESS_MENUS = (
    "inbox",
    "ledger_projects",
    "ledger_items",
    "search",
    "ledger_board",
    "summary_reports",
    "summary_worklogs",
)


@router.get("", response_model=list[ProjectOut], summary="项目列表")
def list_projects(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
    include_archived: bool = False,
) -> list[ProjectOut]:
    """项目列表。"""
    return [
        ProjectOut.model_validate(project)
        for project in project_service.list_projects(
            db,
            data_scope=resolve_data_scope(db, user),
            include_archived=include_archived,
        )
    ]


@router.get("/summary", response_model=list[ProjectSummary], summary="项目维度汇总")
def list_project_summaries(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
) -> list[ProjectSummary]:
    """项目维度汇总。"""
    return [
        ProjectSummary(**row)
        for row in project_service.list_project_summaries(
            db,
            data_scope=resolve_data_scope(db, user),
        )
    ]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED, summary="新建项目")
def create_project(
    payload: ProjectCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_PROJECT_ADD, "ledger_projects"))],
) -> ProjectOut:
    """新建项目。"""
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
    actor: Annotated[User, Depends(require_menu_permission(PERM_PROJECT_EDIT, "ledger_projects"))],
) -> ProjectOut:
    """更新项目。"""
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
    actor: Annotated[User, Depends(require_menu_permission(PERM_PROJECT_REMOVE, "ledger_projects"))],
) -> None:
    """删除项目。"""
    project_service.delete_project(
        db,
        project_service.get_project(db, project_id, data_scope=resolve_data_scope(db, actor)),
    )
