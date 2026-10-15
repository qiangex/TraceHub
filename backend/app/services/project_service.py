"""项目相关业务。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project
from app.schemas.project import ProjectCreate, ProjectUpdate


def list_projects(db: Session) -> list[Project]:
    return list(db.execute(select(Project).order_by(Project.sort_order, Project.id)).scalars())


def get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")
    return project


def create_project(db: Session, payload: ProjectCreate) -> Project:
    if db.execute(select(Project).where(Project.name == payload.name)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目名称已存在")
    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, project: Project, payload: ProjectUpdate) -> Project:
    data = payload.model_dump(exclude_unset=True)
    if name := data.get("name"):
        existing = db.execute(
            select(Project).where(Project.name == name, Project.id != project.id)
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目名称已存在")
    for field_name, value in data.items():
        setattr(project, field_name, value)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    """项目下的记录不会被删除，只是解除归属（外键 SET NULL）。"""
    db.delete(project)
    db.commit()
