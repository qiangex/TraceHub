"""项目相关业务。"""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.data_scope import (
    DataScope,
    apply_item_scope,
    apply_project_scope,
    assignable_dept_ids,
    can_access_user,
    default_business_dept_id,
)
from app.core.time import local_today
from app.db.base import utcnow
from app.models import Dept, Item, ItemStatus, Project, User
from app.models.enums import ITEM_CLOSED_STATUSES
from app.schemas.ledger.project import ProjectCreate, ProjectUpdate
from app.services.ledger.item import STALE_DAYS_DEFAULT


def list_projects(
    db: Session,
    data_scope: DataScope | None = None,
    *,
    include_archived: bool = False,
) -> list[Project]:
    """列出数据范围内的项目。"""
    stmt = apply_project_scope(select(Project), data_scope)
    if not include_archived:
        stmt = stmt.where(Project.status == "active")
    return list(db.execute(stmt.order_by(Project.sort_order, Project.id)).scalars())


def list_project_summaries(
    db: Session,
    stale_days: int = STALE_DAYS_DEFAULT,
    data_scope: DataScope | None = None,
) -> list[dict]:
    """项目维度汇总：每个项目还有多少待办、超期和长期未更新。"""
    projects = list(
        db.execute(
            apply_project_scope(select(Project), data_scope).order_by(Project.sort_order, Project.id)
        ).scalars()
    )
    today = local_today()
    stale_threshold = utcnow() - timedelta(days=stale_days)
    open_statuses = list(ITEM_CLOSED_STATUSES)
    active = Item.deleted_at.is_(None)

    status_rows = db.execute(
        apply_item_scope(
            select(Item.project_id, Item.status, func.count(Item.id)).where(active),
            data_scope,
        ).group_by(Item.project_id, Item.status)
    ).all()
    overdue_map = dict(
        db.execute(
            apply_item_scope(
                select(Item.project_id, func.count(Item.id)).where(
                    active,
                    Item.status.not_in(open_statuses),
                    Item.due_date.is_not(None),
                    Item.due_date < today,
                ),
                data_scope,
            ).group_by(Item.project_id)
        ).all()
    )
    stale_map = dict(
        db.execute(
            apply_item_scope(
                select(Item.project_id, func.count(Item.id)).where(
                    active,
                    Item.status.not_in(open_statuses),
                    Item.last_activity_at < stale_threshold,
                ),
                data_scope,
            ).group_by(Item.project_id)
        ).all()
    )

    status_map: dict[int | None, dict[str, int]] = {}
    for project_id, item_status, count in status_rows:
        status_map.setdefault(project_id, {})[item_status] = count

    def build(
        lookup_key: int | None,
        display_id: int,
        name: str,
        dept_id: int | None = None,
        dept_name: str | None = None,
    ) -> dict:
        """lookup_key 用于查表（未归类为 None），display_id 是返回给前端的项目 ID。"""
        counts = status_map.get(lookup_key, {})
        return {
            "project_id": display_id,
            "name": name,
            "dept_id": dept_id,
            "dept_name": dept_name,
            "total": sum(counts.values()),
            "pending": counts.get(ItemStatus.PENDING, 0),
            "in_progress": counts.get(ItemStatus.IN_PROGRESS, 0),
            "done": counts.get(ItemStatus.DONE, 0),
            "on_hold": counts.get(ItemStatus.ON_HOLD, 0),
            "wont_do": counts.get(ItemStatus.WONT_DO, 0),
            "overdue": overdue_map.get(lookup_key, 0),
            "stale": stale_map.get(lookup_key, 0),
        }

    summaries = [
        build(project.id, project.id, project.name, project.dept_id, project.dept_name)
        for project in projects
    ]
    if status_map.get(None):
        summaries.append(build(None, 0, "未归类"))
    return summaries


def get_project(
    db: Session,
    project_id: int,
    data_scope: DataScope | None = None,
    *,
    require_active: bool = False,
) -> Project:
    """按 ID 读取项目。"""
    stmt = apply_project_scope(select(Project).where(Project.id == project_id), data_scope)
    if require_active:
        stmt = stmt.where(Project.status == "active")
    project = db.execute(stmt).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")
    return project


def create_project(
    db: Session,
    payload: ProjectCreate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Project:
    """创建项目。"""
    if db.execute(select(Project).where(Project.name == payload.name)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目名称已存在")
    owner_id = payload.owner_id or actor.id
    _ensure_owner_access(db, owner_id, data_scope)
    dept_id = _resolve_dept_id(db, actor, data_scope, payload.dept_id)
    project = Project(
        **payload.model_dump(exclude={"dept_id", "owner_id"}),
        dept_id=dept_id,
        owner_id=owner_id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(
    db: Session,
    project: Project,
    payload: ProjectUpdate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Project:
    """更新项目。"""
    data = payload.model_dump(exclude_unset=True)
    if name := data.get("name"):
        existing = db.execute(
            select(Project).where(Project.name == name, Project.id != project.id)
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目名称已存在")
    if "owner_id" in data:
        _ensure_owner_access(db, data["owner_id"], data_scope)
    if "dept_id" in data:
        data["dept_id"] = _resolve_dept_id(db, actor, data_scope, data["dept_id"])
    for field_name, value in data.items():
        setattr(project, field_name, value)
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    """项目下的记录不会被删除，只是解除归属（外键 SET NULL）。"""
    db.delete(project)
    db.commit()


def _resolve_dept_id(
    db: Session,
    actor: User,
    data_scope: DataScope | None,
    preferred_dept_id: int | None,
) -> int:
    """校验并解析项目归属部门。"""
    if data_scope is None:
        dept_id = preferred_dept_id or actor.dept_id
        if dept_id is None:
            dept_id = db.execute(
                select(Dept.id)
                .where(Dept.status == "0")
                .order_by(Dept.parent_id.nulls_first(), Dept.id)
                .limit(1)
            ).scalar_one_or_none()
    else:
        allowed_ids = assignable_dept_ids(db, actor, data_scope)
        if preferred_dept_id is not None and preferred_dept_id not in allowed_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
        dept_id = default_business_dept_id(db, actor, data_scope, preferred_dept_id)
    if dept_id is None:
        if data_scope is not None and not data_scope.unrestricted:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有可用的数据归属部门")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先在系统中配置部门")
    return dept_id


def _ensure_owner_access(
    db: Session,
    owner_id: int | None,
    data_scope: DataScope | None,
) -> None:
    """校验负责人属于当前数据范围。"""
    if owner_id is None:
        return
    owner = db.get(User, owner_id)
    if owner is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="项目负责人不存在")
    if not can_access_user(owner, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该数据范围的权限")
