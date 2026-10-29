"""记录模型。"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.core.config import settings
from app.models.enums import ItemStatus, ItemType, LogKind, Priority
from app.schemas.project import ProjectOut
from app.schemas.tag import TagOut
from app.schemas.user import UserBrief


class ItemCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    type: ItemType = ItemType.REQUIREMENT
    description: str | None = None
    project_id: int | None = None
    dept_id: int | None = None
    source: str | None = Field(default=None, max_length=255)
    raw_text: str | None = None
    reporter_id: int | None = None
    assignee_id: int | None = None
    status: ItemStatus = ItemStatus.PENDING
    priority: Priority = Priority.MEDIUM
    due_date: date | None = None
    estimated_days: float | None = Field(default=None, ge=0, le=3650, description="估点（计划人天）")
    external_ref: str | None = Field(default=None, max_length=128)
    tag_ids: list[int] = Field(default_factory=list)
    ai_meta: dict | None = None


class ItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    type: ItemType | None = None
    description: str | None = None
    project_id: int | None = None
    dept_id: int | None = None
    source: str | None = Field(default=None, max_length=255)
    raw_text: str | None = None
    reporter_id: int | None = None
    assignee_id: int | None = None
    status: ItemStatus | None = None
    priority: Priority | None = None
    due_date: date | None = None
    estimated_days: float | None = Field(default=None, ge=0, le=3650, description="估点（计划人天）")
    external_ref: str | None = Field(default=None, max_length=128)
    tag_ids: list[int] | None = None


class StatusChangeRequest(BaseModel):
    to: ItemStatus
    note: str | None = Field(default=None, max_length=2000)


class ItemBatchRequest(BaseModel):
    """批量操作请求。

    只支持台账里真正会批量做的四件事：改状态、改项目、改负责人、加减标签。
    不做通用批处理——那会变成另一个产品。
    """

    ids: list[int] = Field(min_length=1, max_length=200, description="要操作的记录 ID")
    status: ItemStatus | None = Field(default=None, description="批量改状态")
    project_id: int | None = Field(default=None, description="批量调整到某个项目")
    assignee_id: int | None = Field(default=None, description="批量指派给某人")
    clear_assignee: bool = Field(default=False, description="清空负责人，和 assignee_id 互斥")
    add_tag_ids: list[int] = Field(default_factory=list, description="批量加标签")
    remove_tag_ids: list[int] = Field(default_factory=list, description="批量去标签")

    @model_validator(mode="after")
    def _at_least_one_change(self) -> "ItemBatchRequest":
        if not any(
            [
                self.status,
                self.project_id,
                self.assignee_id,
                self.clear_assignee,
                self.add_tag_ids,
                self.remove_tag_ids,
            ]
        ):
            raise ValueError("至少要指定一项要改的内容")
        if self.assignee_id is not None and self.clear_assignee:
            raise ValueError("assignee_id 与 clear_assignee 不能同时使用")
        return self


class ItemBatchResult(BaseModel):
    updated: int = Field(description="实际改动的记录数")
    missing: list[int] = Field(default_factory=list, description="不存在的记录 ID")


class ItemBatchDeleteRequest(BaseModel):
    """批量软删除请求。"""

    ids: list[int] = Field(min_length=1, max_length=200, description="要删除的记录 ID")


class ItemBatchDeleteResult(BaseModel):
    deleted: int = Field(description="实际移入回收站的记录数")
    missing: list[int] = Field(default_factory=list, description="不存在或无权访问的记录 ID")


class ItemPurgeRequest(BaseModel):
    """彻底删除请求。

    空勾选必须显式传 ``purge_all``，避免客户端漏传 ids 时误清空回收站。
    """

    ids: list[int] = Field(default_factory=list, max_length=200, description="要彻底删除的回收站记录 ID")
    purge_all: bool = Field(default=False, description="清空当前数据权限范围内的全部回收站记录")

    @model_validator(mode="after")
    def _validate_scope(self) -> "ItemPurgeRequest":
        if not self.ids and not self.purge_all:
            raise ValueError("请选择要彻底删除的记录，或确认清空回收站")
        if self.ids and self.purge_all:
            raise ValueError("不能同时指定记录和清空回收站")
        return self


class ItemPurgeResult(BaseModel):
    purged: int = Field(description="实际彻底删除的记录数")
    missing: list[int] = Field(default_factory=list, description="不存在、无权访问或不在回收站的记录 ID")


class ItemBrief(BaseModel):
    """列表行。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    type: ItemType
    title: str
    status: ItemStatus
    priority: Priority
    project_id: int | None = None
    project: ProjectOut | None = None
    dept_id: int
    dept_name: str | None = None
    assignee: UserBrief | None = None
    due_date: date | None = None
    estimated_days: float | None = None
    tags: list[TagOut] = Field(default_factory=list)
    last_activity_at: datetime
    created_at: datetime
    updated_at: datetime


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    content_type: str | None = None
    size: int
    uploader: UserBrief | None = None
    created_at: datetime

    @computed_field
    @property
    def url(self) -> str:
        """下载地址由 id 推导，避免在每个返回点手工拼接。"""
        return f"{settings.api_prefix}/attachments/{self.id}/download"


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: LogKind
    body: str
    meta: dict | None = None
    author: UserBrief | None = None
    occurred_at: datetime


class LogCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class ItemDetail(ItemBrief):
    description: str | None = None
    source: str | None = None
    raw_text: str | None = None
    reporter: UserBrief | None = None
    completed_at: datetime | None = None
    external_ref: str | None = None
    ai_meta: dict | None = None
    # 工时小结：明细在 worklogs 接口里拿，这里只给估点 / 实际 / 差额三个数
    actual_days: float = 0
    worklog_count: int = 0
    logs: list[LogOut] = Field(default_factory=list)
    attachments: list[AttachmentOut] = Field(default_factory=list)

    @field_validator("description", "raw_text", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        return value


class BoardColumn(BaseModel):
    key: str
    label: str
    items: list[ItemBrief] = Field(default_factory=list)
