"""资料版本接口模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.system.user import UserBrief

LibraryVersionStatus = Literal["processing", "ready", "failed"]


class LibraryVersionOut(BaseModel):
    """资料版本出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    version_no: int
    original_filename: str
    content_type: str | None = None
    extension: str
    size: int
    sha256: str
    status: LibraryVersionStatus
    preview_status: str
    ocr_status: str
    index_status: str
    match_score: float | None = None
    match_reason: dict | None = None
    version_note: str | None = None
    uploader: UserBrief | None = None
    created_at: datetime
    updated_at: datetime
    link_count: int = 0
