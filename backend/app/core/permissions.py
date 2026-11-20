"""RBAC 权限收集与授权边界。"""

from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import (
    SCOPE_CUSTOM,
    SCOPE_SELF,
    resolve_data_scope,
)
from app.models import Dept, Menu, MenuType, Role, User, role_menus, user_roles

PROTECTED_ADMIN_ROLE_KEY = "admin"
PROTECTED_ADMIN_USERNAME = "admin"

# 台账核心实体统一使用 `ledger:*`；标签属于系统字典，沿用 `system:tag:*`。
PERM_ITEM_ADD = "ledger:item:add"
PERM_ITEM_EDIT = "ledger:item:edit"
PERM_ITEM_REMOVE = "ledger:item:remove"
PERM_WORKLOG_ADD = "ledger:worklog:add"
PERM_WORKLOG_EDIT = "ledger:worklog:edit"
PERM_WORKLOG_REMOVE = "ledger:worklog:remove"
PERM_ATTACHMENT_ADD = "ledger:attachment:add"
PERM_ATTACHMENT_REMOVE = "ledger:attachment:remove"
PERM_PROJECT_ADD = "ledger:project:add"
PERM_PROJECT_EDIT = "ledger:project:edit"
PERM_PROJECT_REMOVE = "ledger:project:remove"
PERM_SYSTEM_USER_ADD = "system:user:add"
PERM_SYSTEM_USER_EDIT = "system:user:edit"
PERM_SYSTEM_USER_REMOVE = "system:user:remove"
PERM_SYSTEM_ROLE_ADD = "system:role:add"
PERM_SYSTEM_ROLE_EDIT = "system:role:edit"
PERM_SYSTEM_ROLE_REMOVE = "system:role:remove"
PERM_SYSTEM_ROLE_ASSIGN = "system:role:assign"
PERM_SYSTEM_ROLE_MEMBER = "system:role:member"
PERM_SYSTEM_MENU_ADD = "system:menu:add"
PERM_SYSTEM_MENU_EDIT = "system:menu:edit"
PERM_SYSTEM_MENU_REMOVE = "system:menu:remove"
PERM_SYSTEM_DEPT_ADD = "system:dept:add"
PERM_SYSTEM_DEPT_EDIT = "system:dept:edit"
PERM_SYSTEM_DEPT_REMOVE = "system:dept:remove"
PERM_SYSTEM_TAG_ADD = "system:tag:add"
PERM_SYSTEM_TAG_EDIT = "system:tag:edit"
PERM_SYSTEM_TAG_REMOVE = "system:tag:remove"
PERM_LIBRARY_UPLOAD = "library:document:upload"
PERM_LIBRARY_EDIT = "library:document:edit"
PERM_LIBRARY_REMOVE = "library:document:remove"
PERM_LIBRARY_LINK_ADD = "library:link:add"
PERM_LIBRARY_LINK_REMOVE = "library:link:remove"
PERM_IMPORT_ADD = "library:import:add"
PERM_IMPORT_RETRY = "library:import:retry"
PERM_IMPORT_COMMIT = "library:import:commit"
PERM_AI_PROVIDER_ADD = "ai:provider:add"
PERM_AI_PROVIDER_EDIT = "ai:provider:edit"
PERM_AI_PROVIDER_REMOVE = "ai:provider:remove"
PERM_AI_PROVIDER_TEST = "ai:provider:test"
PERM_AI_LOG_VIEW = "ai:log:view"

# 运维档案：单位是权限入口，服务器/部署/数据库跟随单位访问。
PERM_OPS_UNIT_ADD = "ops:unit:add"
PERM_OPS_UNIT_EDIT = "ops:unit:edit"
PERM_OPS_UNIT_REMOVE = "ops:unit:remove"
PERM_OPS_UNIT_RESTORE = "ops:unit:restore"
PERM_OPS_UNIT_PURGE = "ops:unit:purge"
PERM_OPS_UNIT_LOCK = "ops:unit:lock"
PERM_OPS_UNIT_DELETE_APPROVE = "ops:unit:delete-approve"
PERM_OPS_SERVER_ADD = "ops:server:add"
PERM_OPS_SERVER_EDIT = "ops:server:edit"
PERM_OPS_SERVER_REMOVE = "ops:server:remove"
PERM_OPS_DEPLOYMENT_ADD = "ops:deployment:add"
PERM_OPS_DEPLOYMENT_EDIT = "ops:deployment:edit"
PERM_OPS_DEPLOYMENT_REMOVE = "ops:deployment:remove"
PERM_OPS_DATABASE_ADD = "ops:database:add"
PERM_OPS_DATABASE_EDIT = "ops:database:edit"
PERM_OPS_DATABASE_REMOVE = "ops:database:remove"
PERM_OPS_ATTACHMENT_ADD = "ops:attachment:add"
PERM_OPS_ATTACHMENT_REMOVE = "ops:attachment:remove"
PERM_OPS_SECRET_VIEW = "ops:secret:view"
PERM_OPS_CHANGE_VIEW = "ops:change:view"
PERM_OPS_PURGE_RECORD_VIEW = "ops:purge-record:view"


def is_protected_admin_user(user: User) -> bool:
    """判断是否为不可移除系统管理员角色的内置管理员账号。"""
    return user.username == PROTECTED_ADMIN_USERNAME


@dataclass(frozen=True)
class MenuAccess:
    """当前用户可访问菜单的路由与展示信息。"""

    route_key: str
    menu_type: str
    menu_name: str
    order_num: int
    visible: str
    icon: str | None
    active_menu: str | None
    query_param: str | None
    is_cache: str


def _enabled_menus(db: Session, user: User) -> list[Menu]:
    """返回用户通过启用角色获得的菜单，并要求完整父链也被授权和启用。"""
    assigned = list(
        db.execute(
            select(Menu)
            .join(role_menus, role_menus.c.menu_id == Menu.id)
            .join(Role, Role.id == role_menus.c.role_id)
            .join(user_roles, user_roles.c.role_id == Role.id)
            .where(
                user_roles.c.user_id == user.id,
                Role.status == "0",
            )
            .distinct()
        )
        .scalars()
        .unique()
    )
    assigned_ids = {menu.id for menu in assigned}
    all_menus = {menu.id: menu for menu in db.execute(select(Menu)).scalars()}
    status_cache: dict[int, bool] = {}

    def is_enabled(menu: Menu) -> bool:
        """判断菜单自身及完整父链是否都处于启用状态。"""
        if menu.id in status_cache:
            return status_cache[menu.id]
        parent = all_menus.get(menu.parent_id) if menu.parent_id is not None else None
        enabled = (
            menu.status == "0"
            and (
                menu.parent_id is None
                or (
                    parent is not None
                    and parent.id in assigned_ids
                    and is_enabled(parent)
                )
            )
        )
        status_cache[menu.id] = enabled
        return enabled

    return [menu for menu in assigned if is_enabled(menu)]


def get_role_keys(user: User) -> list[str]:
    """返回用户启用中的角色标识。"""
    return [role.role_key for role in user.roles if role.status == "0"]


def collect_permissions(db: Session, user: User) -> list[str]:
    """汇总启用角色关联的权限码。"""
    return sorted({menu.perms for menu in _enabled_menus(db, user) if menu.perms})


def collect_role_permissions(role: Role) -> set[str]:
    """返回角色直接关联的按钮权限，用于判断授权上限。

    停用菜单也要计入：否则可能先分配一个当前停用的高权限按钮，
    等菜单启用后形成延迟提权。
    """
    return {menu.perms for menu in role.menus if menu.perms}


def collect_menu_access(db: Session, user: User) -> list[MenuAccess]:
    """汇总当前用户可访问的菜单及其展示配置。"""
    menus = [menu for menu in _enabled_menus(db, user) if menu_route_key(menu)]
    menus.sort(key=lambda menu: (menu.order_num, menu.id))

    return [
        MenuAccess(
            route_key=menu_route_key(menu) or "",
            menu_type=menu.menu_type,
            menu_name=menu.menu_name,
            order_num=menu.order_num,
            visible=menu.visible,
            icon=menu.icon,
            active_menu=menu.active_menu,
            query_param=menu.query_param,
            is_cache=menu.is_cache,
        )
        for menu in menus
    ]


def menu_route_key(menu: Menu) -> str | None:
    """返回菜单对应的静态路由键；目录用路径推导，便于同步目录名称和图标。"""
    if menu.route_name:
        return menu.route_name
    if menu.menu_type != MenuType.DIRECTORY or not menu.path:
        return None

    path = menu.path.strip("/")
    if not path:
        return None
    return "sys" if path == "system" else path.replace("/", "_")


def has_any_menu_access(db: Session, user: User, route_keys: tuple[str, ...] = ()) -> bool:
    """判断用户是否拥有任一指定菜单；不指定菜单时只要求至少有一个菜单。"""
    assigned_keys = {
        menu.route_key
        for menu in collect_menu_access(db, user)
        if menu.menu_type == MenuType.MENU
    }
    if not route_keys:
        return bool(assigned_keys)

    return not assigned_keys.isdisjoint(route_keys)


def has_permission(db: Session, user: User, permission: str) -> bool:
    """判断用户是否具备指定权限。"""
    permissions = collect_permissions(db, user)
    return "*" in permissions or permission in permissions


def ensure_can_assign_role(db: Session, actor: User, role: Role) -> None:
    """阻止操作者授予超过自身能力或数据范围的角色。"""
    if is_protected_admin_user(actor):
        return
    _ensure_role_key_assignable(actor, role.role_key)
    _ensure_permissions_assignable(db, actor, collect_role_permissions(role))
    _ensure_menu_access_assignable(db, actor, role.menus)
    _ensure_data_scope_assignable(
        db,
        actor,
        role.data_scope,
        {dept.id for dept in role.depts},
        role.dept_check_strictly,
    )


def ensure_role_permission_scope(db: Session, actor: User, role: Role) -> None:
    """校验操作者能支配角色现有的菜单权限，避免编辑时静默缩小或扩大授权。"""
    if is_protected_admin_user(actor):
        return
    _ensure_role_key_assignable(actor, role.role_key)
    _ensure_permissions_assignable(db, actor, collect_role_permissions(role))
    _ensure_menu_access_assignable(db, actor, role.menus)


def ensure_can_configure_role(
    db: Session,
    actor: User,
    *,
    role_key: str,
    menus: list[Menu],
    data_scope: str,
    dept_ids: set[int],
    dept_check_strictly: bool,
) -> None:
    """校验角色配置本身没有超过操作者能授予的上限。"""
    if is_protected_admin_user(actor):
        return
    _ensure_role_key_assignable(actor, role_key)
    _ensure_permissions_assignable(db, actor, {menu.perms for menu in menus if menu.perms})
    _ensure_menu_access_assignable(db, actor, menus)
    _ensure_data_scope_assignable(
        db,
        actor,
        data_scope,
        dept_ids,
        dept_check_strictly,
    )


def ensure_menu_change_authorized(
    db: Session,
    actor: User,
    *,
    perms: str | None,
    route_name: str | None,
    parent_id: int | None,
) -> None:
    """校验菜单维护者只能改动自己已拥有的权限、页面和父菜单。

    菜单同时承载页面授权和按钮权限，编辑菜单等于改写 RBAC 规则本身；
    如果只校验 ``system:menu:edit``，维护者就能把 ``*`` 写进自己可访问的菜单，
    或把新按钮挂到已授权页面下，从而取得从未被授予的权限。
    """
    if is_protected_admin_user(actor):
        return

    actor_permissions = set(collect_permissions(db, actor))
    if "*" in actor_permissions:
        return

    if perms:
        requested = {item.strip() for item in perms.split(",") if item.strip()}
        # ``*`` 是鉴权里的全量通配符，不能通过菜单维护接口写入或继承。
        if "*" in requested:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能配置通配权限")
        if not requested.issubset(actor_permissions):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能配置超出自身权限的菜单")

    if route_name:
        actor_routes = {
            access.route_key
            for access in collect_menu_access(db, actor)
            if access.menu_type == MenuType.MENU
        }
        if route_name not in actor_routes:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能配置超出自身页面权限的菜单")

    if parent_id is not None:
        actor_menu_ids = {menu.id for menu in _enabled_menus(db, actor)}
        if parent_id not in actor_menu_ids:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能把菜单挂到自身不可见的上级菜单")

def _ensure_role_key_assignable(actor: User, role_key: str) -> None:
    """校验角色标识不会越权授予。"""
    if role_key == PROTECTED_ADMIN_ROLE_KEY:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有内置管理员可以分配系统管理员角色")


def _ensure_permissions_assignable(db: Session, actor: User, permissions: set[str]) -> None:
    """校验操作者只能授予自己拥有的权限。"""
    actor_permissions = set(collect_permissions(db, actor))
    if "*" in actor_permissions:
        return
    if not permissions.issubset(actor_permissions):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能授予超出自身权限的角色")


def _ensure_menu_access_assignable(db: Session, actor: User, menus: list[Menu]) -> None:
    """页面路由也必须落在操作者自己的可见菜单内，避免只凭按钮权限越权。"""
    actor_permissions = set(collect_permissions(db, actor))
    if "*" in actor_permissions:
        return

    actor_routes = {access.route_key for access in collect_menu_access(db, actor)}
    requested_routes = {
        route_key
        for menu in menus
        if menu.menu_type != MenuType.BUTTON
        if (route_key := menu_route_key(menu))
    }
    if not requested_routes.issubset(actor_routes):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能授予超出自身页面权限的角色")


def _ensure_data_scope_assignable(
    db: Session,
    actor: User,
    data_scope: str,
    dept_ids: set[int],
    dept_check_strictly: bool,
) -> None:
    """校验操作者不能配置超出自身范围的数据权限。"""
    actor_scope = resolve_data_scope(db, actor)
    if actor_scope.unrestricted:
        return

    if data_scope == SCOPE_SELF:
        return
    if data_scope != SCOPE_CUSTOM:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能授予超出自身数据范围的角色")

    if not dept_ids.issubset(actor_scope.dept_ids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能授予超出自身数据范围的角色")
    if dept_check_strictly and not _descendant_dept_ids(db, dept_ids).issubset(actor_scope.dept_ids):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能授予超出自身数据范围的角色")


def _descendant_dept_ids(db: Session, root_ids: set[int]) -> set[int]:
    """返回部门自身及全部后代编号。"""
    if not root_ids:
        return set()
    children: dict[int | None, list[int]] = {}
    for dept_id, parent_id in db.execute(select(Dept.id, Dept.parent_id)).all():
        children.setdefault(parent_id, []).append(dept_id)

    result = set(root_ids)
    stack = list(root_ids)
    while stack:
        parent_id = stack.pop()
        for child_id in children.get(parent_id, []):
            if child_id not in result:
                result.add(child_id)
                stack.append(child_id)
    return result
