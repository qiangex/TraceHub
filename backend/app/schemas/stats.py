"""统计与报表模型。"""

from datetime import date

from pydantic import BaseModel

from app.schemas.project import ProjectSummary


class CountBucket(BaseModel):
    key: str
    label: str
    count: int


class Overview(BaseModel):
    total: int
    open_total: int
    overdue: int
    stale: int
    due_today: int
    by_status: list[CountBucket]
    by_type: list[CountBucket]
    by_priority: list[CountBucket]


class TrendPoint(BaseModel):
    day: date
    created: int
    completed: int


class MyWork(BaseModel):
    assigned: list[int]
    reported: list[int]
    total: int


class DashboardOut(BaseModel):
    overview: Overview
    projects: list[ProjectSummary]
