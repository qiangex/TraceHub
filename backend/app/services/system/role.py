"""角色与权限分配业务。"""

import secrets
import string

from fastapi import HTTPException, status
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_user_scope, can_access_user, resolve_data_scope
from app.core.permissions import (
    PROTECTED_ADMIN_ROLE_KEY,
    PROTECTED_ADMIN_USERNAME,
    collect_menu_access,
    collect_permissions,
    ensure_can_assign_role,
    ensure_can_configure_role,
    ensure_can_manage_role_permissions,
    is_protected_admin_user,
    menu_route_key,
)
from app.models import Dept, Menu, MenuType, Role, User, user_roles
from app.schemas.system.menu import MenuNode
from app.schemas.system.role import (
    RoleBrief,
    RoleCreate,
    RoleDetail,
    RoleOut,
    RolePermissionUpdate,
    RoleUpdate,
)
from app.services.system import menu as menu_service


def list_roles(
    db: Session,
    keyword: str | None = None,
    role_status: str | None = None,
) -> list[RoleOut]:
    """列出角色。"""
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
    """返回全部角色，停用角色仍可保留或预分配，但不产生权限。"""
    roles = db.execute(select(Role).order_by(Role.role_sort, Role.id)).scalars()
    return [RoleBrief.model_validate(role) for role in roles]


def list_role_menu_options(db: Session, actor: User) -> list[MenuNode]:
    """角色权限分配专用的菜单树，只返回操作者可授予的菜单及父链。"""
    if is_protected_admin_user(actor):
        return menu_service.build_menu_tree(db)

    permissions = set(collect_permissions(db, actor))
    if "*" in permissions:
        return menu_service.build_menu_tree(db)

    routes = {access.route_key for access in collect_menu_access(db, actor)}
    menus = list(db.execute(select(Menu).order_by(Menu.order_num, Menu.id)).scalars())
    by_id = {menu.id: menu for menu in menus}
    grantable_ids = {
        menu.id for menu in menus if _is_menu_grantable(menu, permissions, routes)
    }

    included_ids = set(grantable_ids)
    for menu_id in grantable_ids:
        parent_id = by_id[menu_id].parent_id
        while parent_id is not None:
            included_ids.add(parent_id)
            parent = by_id.get(parent_id)
            parent_id = parent.parent_id if parent else None

    return menu_service.build_menu_tree_from_menus(
        [menu for menu in menus if menu.id in included_ids]
    )


def _is_menu_grantable(menu: Menu, permissions: set[str], routes: set[str]) -> bool:
    """判断操作者是否可以授予该菜单。"""
    if menu.perms and menu.perms not in permissions:
        return False
    if menu.menu_type == MenuType.BUTTON:
        return True
    route_key = menu_route_key(menu)
    return not route_key or route_key in routes


def get_role(db: Session, role_id: int) -> Role:
    """按 ID 读取角色。"""
    role = db.execute(
        select(Role)
        .where(Role.id == role_id)
        .options(selectinload(Role.menus), selectinload(Role.depts))
    ).scalar_one_or_none()
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="角色不存在")
    return role


def get_role_detail(db: Session, role: Role) -> RoleDetail:
    """读取角色详情和权限。"""
    detail = RoleDetail.model_validate(role)
    detail.menu_ids = sorted(menu.id for menu in role.menus)
    detail.dept_ids = sorted(dept.id for dept in role.depts)
    return detail


def create_role(db: Session, payload: RoleCreate) -> Role:
    """创建角色。"""
    role = Role(role_key=generate_role_key(db), **payload.model_dump())
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


def update_role(db: Session, role: Role, payload: RoleUpdate, actor: User) -> Role:
    """更新角色。"""
    ensure_can_assign_role(db, actor, role)
    data = payload.model_dump(exclude_unset=True)
    if role.role_key == PROTECTED_ADMIN_ROLE_KEY and data.get("status") == "1":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="系统管理员角色不能停用",
        )

    for field_name, value in data.items():
        setattr(role, field_name, value)

    db.commit()
    db.refresh(role)
    return role


def generate_role_key(db: Session) -> str:
    """生成 5 或 6 位小写字母的随机权限字符。"""
    for _ in range(100):
        length = 5 + secrets.randbelow(2)
        role_key = "".join(secrets.choice(string.ascii_lowercase) for _ in range(length))
        exists = db.execute(select(Role.id).where(Role.role_key == role_key)).scalar_one_or_none()
        if exists is None:
            return role_key
    raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="生成权限字符失败，请重试")


def delete_role(db: Session, role: Role, actor: User) -> None:
    """删除角色。"""
    ensure_can_assign_role(db, actor, role)
    if role.role_key == PROTECTED_ADMIN_ROLE_KEY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="系统管理员角色不能删除",
        )
    db.delete(role)
    db.commit()


def assign_role_permissions(
    db: Session,
    role: Role,
    payload: RolePermissionUpdate,
    actor: User,
) -> RoleDetail:
    """在一次事务内更新角色的菜单权限与数据权限。"""
    if role.role_key == PROTECTED_ADMIN_ROLE_KEY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="系统管理员角色权限由系统维护，不能修改",
        )
    ensure_can_manage_role_permissions(db, actor, role)
    menus = _load_menus(db, payload.menu_ids)
    depts = _load_depts(db, payload.dept_ids)
    ensure_can_configure_role(
        db,
        actor,
        role_key=role.role_key,
        menus=menus,
        data_scope=payload.data_scope,
        dept_ids={dept.id for dept in depts},
        dept_check_strictly=payload.dept_check_strictly,
    )

    role.data_scope = payload.data_scope
    role.menu_check_strictly = payload.menu_check_strictly
    role.dept_check_strictly = payload.dept_check_strictly
    role.menus = menus
    role.depts = depts
    db.commit()
    db.refresh(role)
    return get_role_detail(db, role)


def list_role_users(db: Session, role: Role, data_scope: DataScope | None = None) -> list[User]:
    """返回已经分配到当前角色的用户。"""
    stmt = (
        apply_user_scope(select(User), data_scope)
        .join(user_roles, user_roles.c.user_id == User.id)
        .where(user_roles.c.role_id == role.id)
        .order_by(User.username, User.id)
    )
    return list(db.execute(stmt).scalars())


def list_role_user_options(db: Session, data_scope: DataScope | None = None) -> list[User]:
    """角色分配用户弹窗的候选用户，避免要求额外的用户管理权限。"""
    stmt = apply_user_scope(select(User), data_scope).order_by(User.username, User.id)
    return list(db.execute(stmt).scalars())


def set_role_users(db: Session, role: Role, user_ids: list[int], actor: User) -> list[User]:
    """用完整用户集合替换角色成员，分配与取消授权在同一个事务内完成。"""
    ensure_can_assign_role(db, actor, role)
    scope = resolve_data_scope(db, actor)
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
    assigned_users = list(db.execute(select(User).where(User.id.in_(assigned_ids))).scalars())
    # 看不见的既有成员不能被“整体覆盖”误删；新增/移除只作用于可见范围。
    invisible_assigned_ids = {
        user.id for user in assigned_users if not can_access_user(user, scope)
    }
    for user in existing_users:
        if not can_access_user(user, scope):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该用户数据范围的权限")
    effective_ids = selected_ids | invisible_assigned_ids
    remove_ids = assigned_ids - effective_ids
    add_ids = effective_ids - assigned_ids
    protected_admin_id = db.execute(
        select(User.id).where(User.username == PROTECTED_ADMIN_USERNAME)
    ).scalar_one_or_none()
    if role.role_key == PROTECTED_ADMIN_ROLE_KEY and protected_admin_id in remove_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="系统管理员账号不能移除系统管理员角色",
        )
    if role.role_key == PROTECTED_ADMIN_ROLE_KEY and not is_protected_admin_user(actor):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有内置管理员可以管理管理员角色成员")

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
    return list_role_users(db, role, scope)


def _load_menus(db: Session, menu_ids: list[int]) -> list[Menu]:
    """批量加载角色关联菜单。"""
    unique_ids = set(menu_ids)
    if not unique_ids:
        return []
    menus = list(db.execute(select(Menu).where(Menu.id.in_(unique_ids))).scalars())
    if len(menus) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="包含不存在的菜单")

    # 页面或按钮权限自动补齐父目录，避免角色出现“有子项但侧栏无入口”的断链配置。
    all_menus = {menu.id: menu for menu in db.execute(select(Menu)).scalars()}
    expanded_ids = set(unique_ids)

    for menu in menus:
        parent_id = menu.parent_id
        while parent_id:
            expanded_ids.add(parent_id)
            parent = all_menus.get(parent_id)
            parent_id = parent.parent_id if parent else None

    return [all_menus[menu_id] for menu_id in sorted(expanded_ids)]


def _load_depts(db: Session, dept_ids: list[int]) -> list[Dept]:
    """批量加载角色自定义部门。"""
    unique_ids = set(dept_ids)
    if not unique_ids:
        return []
    depts = list(db.execute(select(Dept).where(Dept.id.in_(unique_ids))).scalars())
    if len(depts) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="包含不存在的部门")
    return depts
