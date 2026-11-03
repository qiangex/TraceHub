"""ORM 模型注册。"""

from app.models.ai_call_log import AiCallLog
from app.models.ai_provider import AiProvider
from app.models.attachment import Attachment
from app.models.code_commit import CodeCommit, code_commit_items
from app.models.code_repository import CodeRepository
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
from app.models.import_task import DocumentImportTask, DocumentImportTaskItem
from app.models.item import Item, item_tags
from app.models.library import (
    LibraryDocument,
    LibraryDocumentChunk,
    LibraryDocumentEvent,
    LibraryDocumentVersion,
    LibraryItemLink,
    LibraryProcessingJob,
    LibraryUploadDraft,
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
    "Attachment",
    "CodeCommit",
    "CodeRepository",
    "DataScope",
    "Dept",
    "DocumentImportTask",
    "DocumentImportTaskItem",
    "Item",
    "ItemStatus",
    "ItemType",
    "LibraryDocument",
    "LibraryDocumentChunk",
    "LibraryDocumentEvent",
    "LibraryDocumentVersion",
    "LibraryItemLink",
    "LibraryProcessingJob",
    "LibraryUploadDraft",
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
    "code_commit_items",
    "item_tags",
    "role_depts",
    "role_menus",
    "user_roles",
]
