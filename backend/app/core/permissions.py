"""RBAC 权限收集。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Menu, Role, User, role_menus, user_roles


def get_role_keys(user: User) -> list[str]:
    """返回用户启用中的角色标识。"""
    return [role.role_key for role in user.roles if role.status == "0"]


def collect_permissions(db: Session, user: User) -> list[str]:
    """汇总启用角色关联的权限码，管理员返回通配权限。"""
    if user.is_admin:
        return ["*"]

    stmt = (
        select(Menu.perms)
        .join(role_menus, role_menus.c.menu_id == Menu.id)
        .join(Role, Role.id == role_menus.c.role_id)
        .join(user_roles, user_roles.c.role_id == Role.id)
        .where(
            user_roles.c.user_id == user.id,
            Role.status == "0",
            Menu.status == "0",
            Menu.perms.is_not(None),
            Menu.perms != "",
        )
        .distinct()
    )
    return sorted(perm for perm in db.execute(stmt).scalars() if perm)


def has_permission(db: Session, user: User, permission: str) -> bool:
    """判断用户是否具备指定权限，管理员始终放行。"""
    if user.is_admin:
        return True
    return permission in collect_permissions(db, user)
