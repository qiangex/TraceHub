"""附件接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.system.user import UserBrief


class AttachmentOut(BaseModel):
    """附件出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    content_type: str | None = None
    size: int
    uploader: UserBrief | None = None
    created_at: datetime
