"""删除申请接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OpsDeleteRequestStatus


class OpsDeleteRequestCreate(BaseModel):
    """提交删除申请。"""

    reason: str = Field(min_length=1, max_length=2000)


class OpsDeleteRequestActionRequest(BaseModel):
    """审批或撤回说明。"""

    note: str | None = Field(default=None, max_length=2000)


class OpsDeleteRequestOut(BaseModel):
    """删除申请出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    unit_code: str | None = None
    unit_name: str | None = None
    requester_id: int | None = None
    requester_name: str
    reason: str
    status: OpsDeleteRequestStatus
    reviewer_id: int | None = None
    reviewer_name: str | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    requester_read_at: datetime | None = None
    is_self_approved: bool
    requested_at: datetime
