"""ORM 模型注册。"""

from app.models.attachment import Attachment
from app.models.dept import Dept
from app.models.enums import (
    DataScope,
    ItemStatus,
    ItemType,
    LogKind,
    MenuType,
    Priority,
    UserRole,
    WorklogKind,
)
from app.models.item import Item, item_tags
from app.models.menu import Menu
from app.models.project import Project
from app.models.role import Role, role_depts, role_menus, user_roles
from app.models.tag import Tag
from app.models.update_log import UpdateLog
from app.models.user import User
from app.models.worklog import Worklog

__all__ = [
    "Attachment",
    "DataScope",
    "Dept",
    "Item",
    "ItemStatus",
    "ItemType",
    "LogKind",
    "Menu",
    "MenuType",
    "Priority",
    "Project",
    "Role",
    "Tag",
    "UpdateLog",
    "User",
    "UserRole",
    "Worklog",
    "WorklogKind",
    "item_tags",
    "role_depts",
    "role_menus",
    "user_roles",
]
