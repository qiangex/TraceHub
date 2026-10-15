"""项目管理。"""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, WriterUser
from app.schemas.project import ProjectCreate, ProjectOut, ProjectSummary, ProjectUpdate
from app.services import project_service, stats_service

router = APIRouter(prefix="/projects", tags=["项目"])


@router.get("", response_model=list[ProjectOut], summary="项目列表")
def list_projects(db: DbSession, _: CurrentUser) -> list[ProjectOut]:
    return [ProjectOut.model_validate(project) for project in project_service.list_projects(db)]


@router.get("/summary", response_model=list[ProjectSummary], summary="项目维度汇总")
def project_summary(db: DbSession, _: CurrentUser) -> list[ProjectSummary]:
    return [ProjectSummary(**row) for row in stats_service.project_summaries(db)]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED, summary="新建项目")
def create_project(payload: ProjectCreate, db: DbSession, _: WriterUser) -> ProjectOut:
    return ProjectOut.model_validate(project_service.create_project(db, payload))


@router.patch("/{project_id}", response_model=ProjectOut, summary="更新项目")
def update_project(project_id: int, payload: ProjectUpdate, db: DbSession, _: WriterUser) -> ProjectOut:
    project = project_service.get_project(db, project_id)
    return ProjectOut.model_validate(project_service.update_project(db, project, payload))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除项目")
def delete_project(project_id: int, db: DbSession, _: WriterUser) -> None:
    project_service.delete_project(db, project_service.get_project(db, project_id))
