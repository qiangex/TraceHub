"""资料库导入任务：批量创建、进度、草稿详情和确认入库。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.schemas.ledger.project import ProjectOut
from app.schemas.library.import_parse import (
    LibraryImportCommitEntry,
    LibraryImportCommitRequest,
    LibraryImportParseResult,
)
from app.schemas.library.link import LibraryRelationType
from app.schemas.system.user import UserBrief

LibraryImportTaskStatus = Literal[
    "queued",
    "parsing",
    "awaiting_confirmation",
    "committing",
    "completed",
    "failed",
]
LibraryImportTaskView = Literal["active", "awaiting", "completed", "failed", "all"]

LIBRARY_IMPORT_TASK_STATUS_LABELS = {
    "queued": "排队中",
    "parsing": "解析中",
    "awaiting_confirmation": "待核对",
    "committing": "生成记录中",
    "completed": "已完成",
    "failed": "失败",
}


class LibraryImportTaskCreate(BaseModel):
    """一次批量导入可包含多份资料；每份资料独立解析、独立失败。"""

    version_ids: list[int] = Field(min_length=1, max_length=50)
    mode: Literal["auto", "rule", "ai"] = "auto"
    project_id: int | None = Field(default=None, description="条目没有项目时的兜底项目")
    assignee_id: int | None = Field(default=None, description="条目没有负责人时的兜底负责人")
    create_worklogs: bool = Field(default=True, description="是否按人天同时生成报工")


class LibraryImportTaskCommitRequest(BaseModel):
    """资料导入任务确认请求。"""
    project_id: int | None = None
    assignee_id: int | None = None
    create_worklogs: bool | None = None
    entries: list[LibraryImportCommitEntry] = Field(min_length=1, max_length=500)


class LibraryImportItemOut(BaseModel):
    """导入任务明细出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int | None = None
    item_code: str
    item_title: str
    created_at: datetime


class LibraryImportTaskOut(BaseModel):
    """资料导入任务出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: str
    status: LibraryImportTaskStatus
    document_id: int | None = None
    version_id: int | None = None
    document_title: str
    version_no: int
    filename: str
    file_type: str
    dept_id: int
    mode: str
    parse_source: str | None = None
    create_worklogs: bool
    project_id: int | None = None
    project: ProjectOut | None = None
    assignee_id: int | None = None
    assignee: UserBrief | None = None
    requested_by: int | None = None
    requester: UserBrief | None = None
    entry_count: int
    warning_count: int
    created_count: int
    worklog_count: int
    attachment_count: int
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("warnings", mode="before")
    @classmethod
    def _warnings_list(cls, value: object) -> object:
        """把可空警告规范为列表。"""
        return value or []

    @computed_field
    @property
    def display_status(self) -> str:
        """对外展示的处理状态。"""
        return LIBRARY_IMPORT_TASK_STATUS_LABELS.get(self.status, self.status)


class LibraryImportTaskDetail(LibraryImportTaskOut):
    """资料导入任务详情出参。"""
    draft: LibraryImportParseResult | None = None
    items: list[LibraryImportItemOut] = Field(default_factory=list)


class LibraryImportTaskStats(BaseModel):
    """资料导入任务统计。"""
    total: int = 0
    running: int = 0
    awaiting: int = 0
    completed: int = 0
    failed: int = 0


class LibraryImportTaskBatchCreateResult(BaseModel):
    """资料导入任务批量创建结果。"""
    batch_id: str
    tasks: list[LibraryImportTaskOut] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class LibraryDocumentCommitRequest(LibraryImportCommitRequest):
    """文档级入库请求：在通用草稿提交上补充资料版本与关联信息。"""

    version_id: int | None = None
    relation_type: LibraryRelationType = "source"
    locator: dict | None = None
    quote: str | None = None
