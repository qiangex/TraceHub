"""工时（人天）相关的入参出参。

对外统一用 float 表示人天（精度到 0.5 足够），模型层用 Numeric(6,2) 存，
避免 Decimal 在 JSON 里被序列化成字符串、前端还得再解析一次。
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import WorklogKind
from app.schemas.common import UpdateValue
from app.schemas.system.user import UserBrief


class WorklogCreate(BaseModel):
    """报工创建入参。"""
    item_id: int | None = Field(default=None, description="关联记录 ID，可不传")
    title: str | None = Field(default=None, max_length=255, description="工时标题；不传时用关联记录标题")
    content: str | None = Field(default=None, max_length=255, description="工作内容明细；不传时与标题相同")
    project_id: int | None = Field(default=None, description="项目 ID，可为空")
    dept_id: int | None = Field(default=None, description="归属部门；默认按关联记录、项目或报工人部门")
    work_date: date = Field(description="报工归属日期，决定这笔工时落在哪个月")
    days: float = Field(gt=0, le=365, multiple_of=0.5, description="人天，支持 0.5 半日")
    kind: WorklogKind = Field(default=WorklogKind.ACTUAL, description="实际报工 / 事后调整")
    note: str | None = Field(default=None, max_length=2000, description="这段时间做了什么")
    user_id: int | None = Field(default=None, description="报工人；不传则记在当前登录人头上")

    @model_validator(mode="after")
    def check_identity(self):
        """至少要有标题、工作内容或一条关联记录，避免出现无法识别用途的工时。"""
        if not self.item_id and not any(
            value and value.strip() for value in (self.title, self.content)
        ):
            raise ValueError("标题、工作内容和关联记录至少填写一项")
        return self


class WorklogUpdate(BaseModel):
    """报工更新入参。"""
    title: str | None = Field(default=None, max_length=255)
    content: str | None = Field(default=None, max_length=255)
    project_id: int | None = None
    dept_id: int | None = None
    work_date: UpdateValue[date] = None
    days: UpdateValue[float] = Field(default=None, gt=0, le=365, multiple_of=0.5)
    kind: UpdateValue[WorklogKind] = None
    note: str | None = Field(default=None, max_length=2000)
    user_id: int | None = None


class WorklogBatchDeleteRequest(BaseModel):
    """报工批量删除请求。"""
    ids: list[int] = Field(min_length=1, max_length=200, description="要删除的报工 ID")


class WorklogBatchDeleteResult(BaseModel):
    """报工批量删除结果。"""
    deleted: int = Field(description="实际删除的报工数")
    missing: list[int] = Field(default_factory=list, description="不存在或无权访问的报工 ID")


class WorklogOut(BaseModel):
    """报工出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int | None = None
    item_code: str
    item_title: str
    title: str
    content: str
    project_id: int | None = None
    project_name: str | None = None
    dept_id: int
    dept_name: str | None = None
    user: UserBrief | None = None
    work_date: date
    days: float
    kind: WorklogKind
    note: str | None = None
    created_at: datetime


class WorklogSummaryRow(BaseModel):
    """汇总行。by_month / by_user / by_project 共用同一个形状。"""

    key: str = Field(description="分组键：2026-04 / 用户 ID / 项目 ID")
    label: str = Field(description="展示名：2026年4月 / 张三 / 客户 A 交付")
    days: float = Field(description="合计人天")
    count: int = Field(description="报工笔数")
    item_count: int = Field(description="涉及记录数")


class WorklogSummaryOut(BaseModel):
    """报工汇总出参。"""
    total_days: float
    total_count: int
    item_count: int
    by_month: list[WorklogSummaryRow] = Field(default_factory=list)
    by_user: list[WorklogSummaryRow] = Field(default_factory=list)
    by_project: list[WorklogSummaryRow] = Field(default_factory=list)


class WorklogReportEntry(BaseModel):
    """上报清单里的一条：按记录或独立工作内容聚合。"""

    item_id: int | None = None
    code: str
    title: str
    project_name: str | None = None
    days: float
    worklog_count: int
    last_work_date: date
    worklogs: list[WorklogOut] = Field(default_factory=list, description="该工作项下的逐笔报工")


class WorklogReportGroup(BaseModel):
    """报工上报分组。"""
    user: UserBrief | None = None
    days: float
    entries: list[WorklogReportEntry] = Field(default_factory=list)


class WorklogReportOut(BaseModel):
    """报工上报清单。"""
    start: date | None = None
    end: date | None = None
    total_days: float
    total_items: int
    groups: list[WorklogReportGroup] = Field(default_factory=list)
    text: str = Field(description="可直接复制上报的 Markdown 清单")
