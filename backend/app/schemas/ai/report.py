"""AI 总结与周期报表接口模型。"""

from pydantic import BaseModel, Field


class AiSummarizeOut(BaseModel):
    """AI 跟进总结。"""
    summary: str
    source: str
    log_count: int


class AiReportStats(BaseModel):
    """AI 报表统计。"""
    days: int
    created: int
    completed: int
    canceled: int
    open: int
    overdue: int
    worklog_days: float = 0


class AiWeeklyReportOut(BaseModel):
    """AI 周报。"""
    text: str
    stats: AiReportStats
    sections: dict[str, list[str]]
    source: str
    sources: list[str] = Field(default_factory=list)
