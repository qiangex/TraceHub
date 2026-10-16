"""工时（人天）相关的入参出参。

对外统一用 float 表示人天（精度到 0.5 足够），模型层用 Numeric(6,2) 存，
避免 Decimal 在 JSON 里被序列化成字符串、前端还得再解析一次。
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import WorklogKind
from app.schemas.user import UserBrief


class WorklogCreate(BaseModel):
    item_id: int = Field(description="报工归属的记录 ID")
    work_date: date = Field(description="报工归属日期，决定这笔工时落在哪个月")
    days: float = Field(gt=0, le=365, description="人天，支持 0.5 半日")
    kind: WorklogKind = Field(default=WorklogKind.ACTUAL, description="实际报工 / 事后调整")
    note: str | None = Field(default=None, max_length=2000, description="这段时间做了什么")
    user_id: int | None = Field(default=None, description="报工人；不传则记在当前登录人头上")


class WorklogUpdate(BaseModel):
    work_date: date | None = None
    days: float | None = Field(default=None, gt=0, le=365)
    kind: WorklogKind | None = None
    note: str | None = Field(default=None, max_length=2000)
    user_id: int | None = None


class WorklogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    item_code: str
    item_title: str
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
    total_days: float
    total_count: int
    item_count: int
    by_month: list[WorklogSummaryRow] = Field(default_factory=list)
    by_user: list[WorklogSummaryRow] = Field(default_factory=list)
    by_project: list[WorklogSummaryRow] = Field(default_factory=list)


class WorklogReportEntry(BaseModel):
    """上报清单里的一条：按记录聚合，一行就是「做了什么 + 多少人天」。"""

    item_id: int
    code: str
    title: str
    project_name: str | None = None
    days: float
    worklog_count: int
    last_work_date: date


class WorklogReportGroup(BaseModel):
    user: UserBrief | None = None
    days: float
    entries: list[WorklogReportEntry] = Field(default_factory=list)


class WorklogReportOut(BaseModel):
    start: date | None = None
    end: date | None = None
    total_days: float
    total_items: int
    groups: list[WorklogReportGroup] = Field(default_factory=list)
    text: str = Field(description="可直接复制上报的 Markdown 清单")
