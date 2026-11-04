"""ORM 模型注册。"""

from app.models.ai_call_log import AiCallLog
from app.models.ai_provider import AiProvider
from app.models.ai_setting import AiSetting
from app.models.attachment import Attachment
from app.models.dept import Dept
from app.models.enums import (
    DataScope,
    ItemStatus,
    ItemType,
    LogKind,
    MenuType,
    Priority,
    WorklogKind,
)
from app.models.import_task import LibraryImportItem, LibraryImportTask
from app.models.item import Item, item_tags
from app.models.library import (
    LibraryChunk,
    LibraryDocument,
    LibraryDraft,
    LibraryEvent,
    LibraryItemLink,
    LibraryJob,
    LibraryVersion,
)
from app.models.menu import Menu
from app.models.project import Project
from app.models.role import Role, role_depts, role_menus, user_roles
from app.models.tag import Tag
from app.models.update_log import UpdateLog
from app.models.user import User
from app.models.worklog import Worklog

__all__ = [
    "AiCallLog",
    "AiProvider",
    "AiSetting",
    "Attachment",
    "DataScope",
    "Dept",
    "Item",
    "ItemStatus",
    "ItemType",
    "LibraryChunk",
    "LibraryDocument",
    "LibraryDraft",
    "LibraryEvent",
    "LibraryImportItem",
    "LibraryImportTask",
    "LibraryItemLink",
    "LibraryJob",
    "LibraryVersion",
    "LogKind",
    "Menu",
    "MenuType",
    "Priority",
    "Project",
    "Role",
    "Tag",
    "UpdateLog",
    "User",
    "Worklog",
    "WorklogKind",
    "item_tags",
    "role_depts",
    "role_menus",
    "user_roles",
]
