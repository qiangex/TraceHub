"""资料导入：解析草稿与确认入库的入参出参。

流程固定为「资料库版本 → 后台解析成草稿 → 人工确认 → 入库」，解析结果先存任务草稿：
Word / Markdown 里的排版千奇百怪，机器切分一定有偏差，入库前必须有人过一眼，
这也和现有的 AI 能力（只出草稿）保持一致。
"""

import math
from datetime import date

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ItemPriority, ItemStatus, ItemType
from app.schemas.ledger.item import ItemBrief


class LibraryImportImage(BaseModel):
    """文档解析阶段暂存的图片；二进制文件不经过前端往返。"""

    key: str
    filename: str
    content_type: str | None = None
    size: int = 0


class LibraryImportEntry(BaseModel):
    """解析出来的一条草稿。字段和记录表单对齐，前端可以直接填进预览表格改。"""

    title: str
    type: ItemType = ItemType.REQUIREMENT
    description: str | None = None
    source: str | None = None
    raw_text: str | None = None
    status: ItemStatus = ItemStatus.PENDING
    priority: ItemPriority = ItemPriority.MEDIUM
    due_date: date | None = None
    estimated_days: float | None = Field(
        default=None, ge=0, le=3650, multiple_of=0.5, description="估点（计划人天）"
    )

    occurred_on: date | None = Field(default=None, description="文档里这条的日期，回填成记录创建时间")
    completed_on: date | None = Field(default=None, description="文档里写明的完成日期")

    days: float | None = Field(
        default=None, gt=0, le=365, multiple_of=0.5, description="条目自带的人天，如【4天】、（0.5天）"
    )
    group: str | None = Field(default=None, description="所属分组标题（Markdown 的 ## 行）")
    group_days: float | None = Field(
        default=None, gt=0, le=365, multiple_of=0.5, description="分组标题上的人天，如【报3天工时】"
    )

    matched: list[str] = Field(default_factory=list, description="命中的解析信号")
    confidence: float = 0.5
    warning: str | None = Field(default=None, description="这条需要人工确认的地方")
    selected: bool = Field(default=True, description="前端默认是否勾选")
    images: list[LibraryImportImage] = Field(default_factory=list, description="确认入库时一并写入附件的图片")

    @field_validator("estimated_days", "days", "group_days", mode="before")
    @classmethod
    def _normalize_half_day(cls, value: object) -> object:
        """导入草稿统一按 0.5 人天取整；否则用户核对完才在提交时收到 422。"""
        if value in (None, ""):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return value
        if not math.isfinite(number):
            return value
        rounded = int(number * 2 + 0.5) / 2
        if 0 < number < 0.5:
            return 0.5
        return rounded


class LibraryImportOptions(BaseModel):
    """上传前需要知道的解析能力和文件限制。"""

    llm_available: bool
    max_upload_mb: int
    supported_extensions: list[str]
    legacy_extensions: dict[str, str]


class LibraryImportParseResult(BaseModel):
    """资料导入解析结果。"""
    filename: str
    file_type: str = Field(description="md / txt / docx / xlsx")
    char_count: int
    entry_count: int
    source: str = Field(default="rule", description="本次用的解析引擎：rule 内置规则 / llm 大模型")
    llm_available: bool = Field(default=False, description="服务端是否配好了大模型")
    import_id: str | None = Field(default=None, description="含图片时的一次性导入批次，用于确认入库")
    entries: list[LibraryImportEntry] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list, description="整份文件级别的问题，如老格式、读不出内容")


class LibraryImportCommitEntry(BaseModel):
    """确认入库时提交的一条。用户在预览表格里改过什么就传什么。"""

    title: str = Field(min_length=1, max_length=255)
    type: ItemType = ItemType.REQUIREMENT
    description: str | None = None
    source: str | None = Field(default=None, max_length=255)
    raw_text: str | None = None
    status: ItemStatus = ItemStatus.PENDING
    priority: ItemPriority = ItemPriority.MEDIUM
    due_date: date | None = None
    estimated_days: float | None = Field(default=None, ge=0, le=3650, multiple_of=0.5)
    occurred_on: date | None = None
    completed_on: date | None = None
    project_id: int | None = None
    assignee_id: int | None = None
    tag_ids: list[int] = Field(default_factory=list)
    image_keys: list[str] = Field(default_factory=list, description="解析阶段分配给这条记录的图片")

    work_days: float | None = Field(
        default=None, gt=0, le=365, multiple_of=0.5, description="顺手报一笔工时；不填就不报"
    )
    work_date: date | None = Field(default=None, description="报工日期，不填用 occurred_on，再没有就用今天")


class LibraryImportCommitRequest(BaseModel):
    """资料导入确认请求。"""
    import_id: str | None = Field(default=None, description="含图片文档的解析批次")
    project_id: int | None = Field(default=None, description="兜底项目：条目自己没带项目就用它")
    assignee_id: int | None = Field(default=None, description="兜底负责人")
    create_worklogs: bool = Field(default=True, description="是否按 work_days 同时写入工时")
    entries: list[LibraryImportCommitEntry] = Field(min_length=1, max_length=500)


class LibraryImportCommitResult(BaseModel):
    """资料导入确认结果。"""
    created: int
    worklogs: int
    attachments: int = 0
    items: list[ItemBrief] = Field(default_factory=list)
