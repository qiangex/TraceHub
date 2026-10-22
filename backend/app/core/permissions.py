"""RBAC 权限收集。"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Menu, MenuType, Role, User, role_menus, user_roles

PROTECTED_ADMIN_ROLE_KEY = "admin"
PROTECTED_ADMIN_USERNAME = "admin"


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


def collect_menu_access(db: Session, user: User) -> list[MenuAccess]:
    """汇总当前用户可访问的菜单及其展示配置。"""
    menus = [menu for menu in _enabled_menus(db, user) if _menu_route_key(menu)]
    menus.sort(key=lambda menu: (menu.order_num, menu.id))

    return [
        MenuAccess(
            route_key=_menu_route_key(menu) or "",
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


def _menu_route_key(menu: Menu) -> str | None:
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
