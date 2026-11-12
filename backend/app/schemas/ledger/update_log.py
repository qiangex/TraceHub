"""跟进时间线接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UpdateLogKind
from app.schemas.system.user import UserBrief


class UpdateLogOut(BaseModel):
    """跟进记录出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: UpdateLogKind
    body: str
    meta: dict | None = None
    author: UserBrief | None = None
    occurred_at: datetime


class UpdateLogCreate(BaseModel):
    """跟进记录创建入参。"""
    body: str = Field(min_length=1, max_length=5000)
