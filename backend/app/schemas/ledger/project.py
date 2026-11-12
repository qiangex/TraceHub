"""项目模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.system.user import UserBrief

ProjectStatus = Literal["active", "archived"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    dept_id: int | None = None
    owner_id: int | None = None
    status: ProjectStatus = "active"
    sort_order: int = 0


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    dept_id: int | None = None
    owner_id: int | None = None
    status: ProjectStatus | None = None
    sort_order: int | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    dept_id: int
    dept_name: str | None = None
    status: str
    sort_order: int
    owner: UserBrief | None = None
    created_at: datetime
    updated_at: datetime


class ProjectSummary(BaseModel):
    """项目维度汇总，用于项目页一屏看清待办量。"""

    project_id: int
    name: str
    dept_id: int | None = None
    dept_name: str | None = None
    total: int = 0
    pending: int = 0
    in_progress: int = 0
    done: int = 0
    on_hold: int = 0
    wont_do: int = 0
    overdue: int = 0
    stale: int = 0
