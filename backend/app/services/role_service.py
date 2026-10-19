"""角色与权限分配业务。"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Dept, Menu, Role, User, user_roles
from app.schemas.role import RoleBrief, RoleCreate, RoleDetail, RoleOut, RoleUpdate


def list_roles(
    db: Session,
    keyword: str | None = None,
    role_status: str | None = None,
) -> list[RoleOut]:
    stmt = select(Role).order_by(Role.role_sort, Role.id)
    if keyword:
        value = f"%{keyword.strip()}%"
        stmt = stmt.where(Role.role_name.ilike(value) | Role.role_key.ilike(value))
    if role_status in {"0", "1"}:
        stmt = stmt.where(Role.status == role_status)
    roles = list(db.execute(stmt).scalars())
    counts = dict(
        db.execute(select(user_roles.c.role_id, func.count(user_roles.c.user_id)).group_by(user_roles.c.role_id)).all()
    )
    return [
        RoleOut.model_validate(role).model_copy(update={"user_count": int(counts.get(role.id, 0))}) for role in roles
    ]


def list_role_options(db: Session) -> list[RoleBrief]:
    """返回启用角色，供用户表单选择。"""
    roles = db.execute(select(Role).where(Role.status == "0").order_by(Role.role_sort, Role.id)).scalars()
    return [RoleBrief.model_validate(role) for role in roles]


def get_role(db: Session, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    return role


def get_role_detail(db: Session, role: Role) -> RoleDetail:
    detail = RoleDetail.model_validate(role)
    detail.menu_ids = sorted(menu.id for menu in role.menus)
    detail.dept_ids = sorted(dept.id for dept in role.depts)
    return detail


def create_role(db: Session, payload: RoleCreate) -> Role:
    if db.execute(select(Role.id).where(Role.role_key == payload.role_key)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="角色标识已存在")
    data = payload.model_dump(exclude={"menu_ids", "dept_ids"})
    role = Role(**data)
    role.menus = _load_menus(db, payload.menu_ids)
    role.depts = _load_depts(db, payload.dept_ids)
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


def update_role(db: Session, role: Role, payload: RoleUpdate) -> Role:
    data = payload.model_dump(exclude_unset=True)
    menu_ids = data.pop("menu_ids", None)
    dept_ids = data.pop("dept_ids", None)

    next_key = data.get("role_key", role.role_key)
    next_status = data.get("status", role.status)
    if role.is_builtin and role.role_key == "admin":
        if next_key != "admin":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="内置管理员角色标识不能修改")
        if next_status != "0":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="内置管理员角色不能停用")

    if next_key != role.role_key:
        existing = db.execute(select(Role.id).where(Role.role_key == next_key, Role.id != role.id)).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="角色标识已存在")

    for field_name, value in data.items():
        setattr(role, field_name, value)
    if menu_ids is not None:
        role.menus = _load_menus(db, menu_ids)
    if dept_ids is not None:
        role.depts = _load_depts(db, dept_ids)

    db.commit()
    db.refresh(role)
    return role


def delete_role(db: Session, role: Role) -> None:
    if role.is_builtin:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="内置角色不能删除")
    assigned = db.execute(
        select(user_roles.c.user_id).where(user_roles.c.role_id == role.id).limit(1)
    ).scalar_one_or_none()
    if assigned is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该角色已分配给用户，不能删除")
    db.delete(role)
    db.commit()


def assign_role_menus(db: Session, role: Role, menu_ids: list[int]) -> RoleDetail:
    role.menus = _load_menus(db, menu_ids)
    db.commit()
    db.refresh(role)
    return get_role_detail(db, role)


def _load_menus(db: Session, menu_ids: list[int]) -> list[Menu]:
    unique_ids = set(menu_ids)
    if not unique_ids:
        return []
    menus = list(db.execute(select(Menu).where(Menu.id.in_(unique_ids))).scalars())
    if len(menus) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="包含不存在的菜单")
    return menus


def _load_depts(db: Session, dept_ids: list[int]) -> list[Dept]:
    unique_ids = set(dept_ids)
    if not unique_ids:
        return []
    depts = list(db.execute(select(Dept).where(Dept.id.in_(unique_ids))).scalars())
    if len(depts) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="包含不存在的部门")
    return depts


def count_active_admins(db: Session, exclude_user_id: int | None = None) -> int:
    """统计启用中的管理员。"""
    stmt = (
        select(func.count(func.distinct(User.id)))
        .outerjoin(user_roles, user_roles.c.user_id == User.id)
        .outerjoin(Role, Role.id == user_roles.c.role_id)
        .where(
            User.is_active.is_(True),
            Role.role_key == "admin",
            Role.status == "0",
        )
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return int(db.execute(stmt).scalar_one())
