"""ORM 模型注册。"""

from app.models.ai import AiCallLog, AiProvider, AiSetting
from app.models.enums import (
    ItemPriority,
    ItemStatus,
    ItemType,
    MenuType,
    RoleDataScope,
    UpdateLogKind,
    WorklogKind,
)
from app.models.ledger import Attachment, Item, Project, Tag, UpdateLog, Worklog, item_tags
from app.models.library import (
    LibraryChunk,
    LibraryDocument,
    LibraryDraft,
    LibraryEvent,
    LibraryImportItem,
    LibraryImportTask,
    LibraryItemLink,
    LibraryJob,
    LibraryVersion,
)
from app.models.system import Dept, Menu, Role, User, role_depts, role_menus, user_roles

__all__ = [
    "AiCallLog",
    "AiProvider",
    "AiSetting",
    "Attachment",
    "Dept",
    "Item",
    "ItemPriority",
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
    "Menu",
    "MenuType",
    "Project",
    "Role",
    "RoleDataScope",
    "Tag",
    "UpdateLogKind",
    "UpdateLog",
    "User",
    "Worklog",
    "WorklogKind",
    "item_tags",
    "role_depts",
    "role_menus",
    "user_roles",
]
