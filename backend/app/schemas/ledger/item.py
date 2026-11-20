"""记录模型。"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ItemPriority, ItemStatus, ItemType
from app.schemas.common import UpdateValue
from app.schemas.ledger.attachment import AttachmentOut
from app.schemas.ledger.project import ProjectOut
from app.schemas.ledger.tag import TagOut
from app.schemas.ledger.update_log import UpdateLogOut
from app.schemas.system.user import UserBrief


class ItemCreate(BaseModel):
    """记录创建入参。"""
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
    priority: ItemPriority = ItemPriority.MEDIUM
    due_date: date | None = None
    estimated_days: float | None = Field(
        default=None, ge=0, le=3650, multiple_of=0.5, description="估点（计划人天）"
    )
    tag_ids: list[int] = Field(default_factory=list)
    ai_meta: dict | None = None


class ItemUpdate(BaseModel):
    """记录更新入参。"""
    title: UpdateValue[str] = Field(default=None, min_length=1, max_length=255)
    type: UpdateValue[ItemType] = None
    description: str | None = None
    project_id: int | None = None
    dept_id: int | None = None
    source: str | None = Field(default=None, max_length=255)
    raw_text: str | None = None
    reporter_id: int | None = None
    assignee_id: int | None = None
    status: UpdateValue[ItemStatus] = None
    priority: UpdateValue[ItemPriority] = None
    due_date: date | None = None
    estimated_days: float | None = Field(
        default=None, ge=0, le=3650, multiple_of=0.5, description="估点（计划人天）"
    )
    tag_ids: list[int] | None = None


class ItemStatusChangeRequest(BaseModel):
    """记录状态变更请求。"""
    to: ItemStatus
    note: str | None = Field(default=None, max_length=2000)


class ItemBatchUpdateRequest(BaseModel):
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
    def _at_least_one_change(self) -> "ItemBatchUpdateRequest":
        """校验更新请求至少包含一个字段。"""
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


class ItemBatchUpdateResult(BaseModel):
    """记录批量更新结果。"""
    updated: int = Field(description="实际改动的记录数")
    missing: list[int] = Field(default_factory=list, description="不存在的记录 ID")


class ItemBatchDeleteRequest(BaseModel):
    """批量软删除请求。"""

    ids: list[int] = Field(min_length=1, max_length=200, description="要删除的记录 ID")


class ItemBatchDeleteResult(BaseModel):
    """记录批量删除结果。"""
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
        """校验彻底删除必须指定记录或明确清空回收站。"""
        if not self.ids and not self.purge_all:
            raise ValueError("请选择要彻底删除的记录，或确认清空回收站")
        if self.ids and self.purge_all:
            raise ValueError("不能同时指定记录和清空回收站")
        return self


class ItemPurgeResult(BaseModel):
    """回收站彻底删除结果。"""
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
    priority: ItemPriority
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


class ItemDetail(ItemBrief):
    """记录详情出参。"""
    description: str | None = None
    source: str | None = None
    raw_text: str | None = None
    reporter: UserBrief | None = None
    completed_at: datetime | None = None
    ai_meta: dict | None = None
    # 工时小结：明细在 worklogs 接口里拿，这里只给估点 / 实际 / 差额三个数
    actual_days: float = 0
    worklog_count: int = 0
    logs: list[UpdateLogOut] = Field(default_factory=list)
    attachments: list[AttachmentOut] = Field(default_factory=list)

    @field_validator("description", "raw_text", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """保留原值；空字符串是否落库由字段和业务约束决定。"""
        return value


class ItemBoardColumn(BaseModel):
    """记录看板列。"""
    key: str
    label: str
    total: int = 0
    items: list[ItemBrief] = Field(default_factory=list)
