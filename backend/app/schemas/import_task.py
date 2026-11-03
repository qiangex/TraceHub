"""资料库导入任务：批量创建、进度、草稿详情和确认入库。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.schemas.document import DocumentCommitEntry, DocumentParseResult
from app.schemas.project import ProjectOut
from app.schemas.user import UserBrief

ImportTaskStatus = Literal[
    "queued",
    "parsing",
    "awaiting_confirmation",
    "committing",
    "completed",
    "failed",
]
ImportTaskView = Literal["active", "awaiting", "completed", "failed", "all"]

STATUS_LABELS = {
    "queued": "排队中",
    "parsing": "解析中",
    "awaiting_confirmation": "待核对",
    "committing": "生成记录中",
    "completed": "已完成",
    "failed": "失败",
}


class ImportTaskCreate(BaseModel):
    """一次批量导入可包含多份资料；每份资料独立解析、独立失败。"""

    version_ids: list[int] = Field(min_length=1, max_length=50)
    mode: Literal["auto", "rule", "ai"] = "auto"
    project_id: int | None = Field(default=None, description="条目没有项目时的兜底项目")
    assignee_id: int | None = Field(default=None, description="条目没有负责人时的兜底负责人")
    create_worklogs: bool = Field(default=True, description="是否按人天同时生成报工")


class ImportTaskCommitRequest(BaseModel):
    project_id: int | None = None
    assignee_id: int | None = None
    create_worklogs: bool | None = None
    entries: list[DocumentCommitEntry] = Field(min_length=1, max_length=500)


class ImportTaskItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int | None = None
    item_code: str
    item_title: str
    created_at: datetime


class ImportTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: str
    status: ImportTaskStatus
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
        return value or []

    @computed_field
    @property
    def display_status(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)


class ImportTaskDetail(ImportTaskOut):
    draft: DocumentParseResult | None = None
    items: list[ImportTaskItemOut] = Field(default_factory=list)


class ImportTaskStats(BaseModel):
    total: int = 0
    running: int = 0
    awaiting: int = 0
    completed: int = 0
    failed: int = 0


class ImportTaskBatchCreateResult(BaseModel):
    batch_id: str
    tasks: list[ImportTaskOut] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
