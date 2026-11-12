"""记录归属：项目、负责人与部门校验。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import (
    DataScope,
    apply_project_scope,
    assignable_dept_ids,
    can_access_user,
    default_business_dept_id,
)
from app.models import Dept, Project, User


def ensure_project(
    db: Session,
    project_id: int | None,
    data_scope: DataScope | None = None,
) -> Project | None:
    """校验项目存在且在当前数据范围内。"""
    if project_id is None:
        return None
    stmt = select(Project).where(Project.id == project_id, Project.status == "active")
    stmt = apply_project_scope(stmt, data_scope)
    project = db.execute(stmt).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目不存在")
    return project


def ensure_assignee(
    db: Session,
    user_id: int | None,
    data_scope: DataScope | None = None,
) -> User | None:
    """校验负责人存在且在当前数据范围内。"""
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="负责人不存在")
    if not can_access_user(user, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
    return user


def resolve_item_dept_id(
    db: Session,
    actor: User,
    data_scope: DataScope | None,
    preferred_dept_id: int | None,
    *,
    project: Project | None,
    reporter: User,
) -> int:
    """按显式指定、项目、提出人、操作人的顺序解析记录归属部门。"""
    if data_scope is None:
        dept_id = (
            preferred_dept_id
            or (project.dept_id if project else None)
            or reporter.dept_id
            or actor.dept_id
            or _first_active_dept_id(db)
        )
    else:
        allowed_ids = assignable_dept_ids(db, actor, data_scope)
        if preferred_dept_id is not None and preferred_dept_id not in allowed_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
        candidates = [
            preferred_dept_id,
            project.dept_id if project else None,
            reporter.dept_id,
            actor.dept_id,
        ]
        dept_id = next((item for item in candidates if item in allowed_ids), None)
        if dept_id is None:
            dept_id = default_business_dept_id(db, actor, data_scope)
    if dept_id is None:
        if data_scope is not None and not data_scope.unrestricted:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有可用的数据归属部门")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    return dept_id


def validate_dept_id(
    db: Session,
    dept_id: int | None,
    actor: User,
    data_scope: DataScope | None,
) -> int:
    """校验显式部门，缺省时回退到当前操作人的默认业务部门。"""
    if dept_id is None:
        dept_id = _first_active_dept_id(db) if data_scope is None else default_business_dept_id(db, actor, data_scope)
    if dept_id is None:
        if data_scope is not None and not data_scope.unrestricted:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有可用的数据归属部门")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    if data_scope is not None and dept_id not in assignable_dept_ids(db, actor, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
    return dept_id


def _first_active_dept_id(db: Session) -> int | None:
    """返回第一个启用部门编号。"""
    return db.execute(
        select(Dept.id).where(Dept.status == "0").order_by(Dept.id).limit(1)
    ).scalar_one_or_none()
