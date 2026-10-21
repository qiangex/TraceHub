"""角色与权限分配业务。"""

import secrets
import string

from fastapi import HTTPException, status
from sqlalchemy import delete, func, insert, select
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
    data = payload.model_dump(exclude={"menu_ids", "dept_ids"})
    role = Role(role_key=_generate_role_key(db), **data)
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

    next_status = data.get("status", role.status)
    if role.is_builtin and role.role_key == "admin":
        if next_status != "0":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="内置管理员角色不能停用")

    for field_name, value in data.items():
        setattr(role, field_name, value)
    if menu_ids is not None:
        role.menus = _load_menus(db, menu_ids)
    if dept_ids is not None:
        role.depts = _load_depts(db, dept_ids)

    db.commit()
    db.refresh(role)
    return role


def _generate_role_key(db: Session) -> str:
    """生成 5 或 6 位小写字母的随机权限字符。"""
    for _ in range(100):
        length = 5 + secrets.randbelow(2)
        role_key = "".join(secrets.choice(string.ascii_lowercase) for _ in range(length))
        exists = db.execute(select(Role.id).where(Role.role_key == role_key)).scalar_one_or_none()
        if exists is None:
            return role_key
    raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="生成权限字符失败，请重试")


def delete_role(db: Session, role: Role) -> None:
    if role.is_builtin and role.role_key == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="超级管理员角色不能删除")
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


def list_role_users(db: Session, role: Role) -> list[User]:
    """返回已经分配到当前角色的用户。"""
    stmt = (
        select(User)
        .join(user_roles, user_roles.c.user_id == User.id)
        .where(user_roles.c.role_id == role.id)
        .order_by(User.username, User.id)
    )
    return list(db.execute(stmt).scalars())


def list_role_user_options(db: Session) -> list[User]:
    """角色分配用户弹窗的候选用户，避免要求额外的用户管理权限。"""
    return list(db.execute(select(User).order_by(User.username, User.id)).scalars())


def set_role_users(db: Session, role: Role, user_ids: list[int]) -> list[User]:
    """用完整用户集合替换角色成员，分配与取消授权在同一个事务内完成。"""
    if role.is_builtin and role.role_key == "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="内置管理员角色的用户不可调整",
        )

    selected_ids = set(user_ids)
    if selected_ids:
        existing_users = list(db.execute(select(User).where(User.id.in_(selected_ids))).scalars())
        if len(existing_users) != len(selected_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="包含不存在的用户",
            )
    else:
        existing_users = []

    assigned_ids = set(
        db.execute(select(user_roles.c.user_id).where(user_roles.c.role_id == role.id)).scalars()
    )
    remove_ids = assigned_ids - selected_ids
    add_ids = selected_ids - assigned_ids

    if remove_ids:
        db.execute(
            delete(user_roles).where(
                user_roles.c.role_id == role.id,
                user_roles.c.user_id.in_(remove_ids),
            )
        )
    if add_ids:
        db.execute(
            insert(user_roles),
            [{"user_id": user_id, "role_id": role.id} for user_id in add_ids],
        )

    db.commit()
    return list_role_users(db, role)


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
