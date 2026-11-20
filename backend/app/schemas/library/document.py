"""资料接口模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UpdateValue
from app.schemas.ledger.project import ProjectOut
from app.schemas.library.version import LibraryVersionOut
from app.schemas.system.user import UserBrief

LibraryDocumentStatus = Literal["active", "recycling"]
LibraryImportStatus = Literal["processing", "ready", "importing", "imported", "unavailable"]


class LibraryDocumentBrief(BaseModel):
    """资料摘要出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    project_id: int | None = None
    project: ProjectOut | None = None
    dept_id: int
    category: str
    description: str | None = None
    uploader: UserBrief | None = None
    status: LibraryDocumentStatus
    current_version_id: int | None = None
    current_version: LibraryVersionOut | None = None
    version_count: int = 0
    link_count: int = 0
    import_status: LibraryImportStatus = "ready"
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LibraryVersionCandidateOut(BaseModel):
    """资料版本候选版本出参。"""
    document: LibraryDocumentBrief
    score: float
    content_score: float
    name_score: float
    structure_score: float
    reason: dict = Field(default_factory=dict)


class LibraryDocumentDetail(LibraryDocumentBrief):
    """资料详情出参。"""
    versions: list[LibraryVersionOut] = Field(default_factory=list)
    events: list["LibraryEventOut"] = Field(default_factory=list)


class LibraryEventOut(BaseModel):
    """资料事件出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    message: str
    meta: dict | None = None
    actor: UserBrief | None = None
    version: LibraryVersionOut | None = None
    created_at: datetime


class LibraryDocumentUpdate(BaseModel):
    """资料更新入参。"""
    title: UpdateValue[str] = Field(default=None, min_length=1, max_length=255)
    project_id: int | None = None
    category: UpdateValue[str] = Field(default=None, min_length=1, max_length=32)
    description: str | None = None


class LibraryDocumentHit(BaseModel):
    """资料命中项。"""
    document: LibraryDocumentBrief
    version: LibraryVersionOut | None = None
    snippet: str | None = None
    locator: dict | None = None
    match_type: Literal["title", "filename", "keyword", "semantic"] = "keyword"
    score: float = 0.0
    ocr_used: bool = False
    duplicate_count: int = 0
