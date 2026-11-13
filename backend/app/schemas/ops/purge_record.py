"""删除凭证接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OpsPurgeRecordOut(BaseModel):
    """删除凭证出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    certificate_no: str
    unit_id_snapshot: int
    unit_code_snapshot: str | None = None
    unit_name_snapshot: str
    request_id_snapshot: int | None = None
    requester_id: int | None = None
    requester_name: str | None = None
    requested_at: datetime | None = None
    reason: str | None = None
    reviewer_id: int | None = None
    reviewer_name: str | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    is_self_approved: bool
    purged_by_id: int | None = None
    purged_by_name: str
    purged_at: datetime
    server_count: int
    deployment_count: int
    database_count: int
    attachment_count: int
    change_log_count: int
