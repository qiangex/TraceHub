"""附件接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.system.user import UserBrief


class OpsAttachmentOut(BaseModel):
    """附件出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    filename: str
    content_type: str | None = None
    size: int
    sha256: str
    uploader: UserBrief | None = None
    deleted_at: datetime | None = None
    created_at: datetime
