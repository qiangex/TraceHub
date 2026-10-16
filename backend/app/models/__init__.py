"""ORM 模型注册。"""

from app.models.attachment import Attachment
from app.models.enums import (
    ItemStatus,
    ItemType,
    LogKind,
    Priority,
    UserRole,
    WorklogKind,
)
from app.models.item import Item, item_tags
from app.models.project import Project
from app.models.tag import Tag
from app.models.update_log import UpdateLog
from app.models.user import User
from app.models.worklog import Worklog

__all__ = [
    "Attachment",
    "Item",
    "ItemStatus",
    "ItemType",
    "LogKind",
    "Priority",
    "Project",
    "Tag",
    "UpdateLog",
    "User",
    "UserRole",
    "Worklog",
    "WorklogKind",
    "item_tags",
]
