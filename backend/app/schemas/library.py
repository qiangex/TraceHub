"""资料库接口模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.schemas.document import DocumentCommitRequest, DocumentParseResult
from app.schemas.project import ProjectOut
from app.schemas.user import UserBrief

LibraryDocumentStatus = Literal["active", "recycling"]
LibraryVersionStatus = Literal["processing", "ready", "failed"]
LibraryRelationType = Literal["source", "evidence", "related"]
LibraryUploadStatus = Literal[
    "processing",
    "needs_confirmation",
    "duplicate",
    "resolved",
    "failed",
]


class LibraryVersionOut(BaseModel):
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


class LibraryDocumentBrief(BaseModel):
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
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LibraryVersionCandidateOut(BaseModel):
    document: LibraryDocumentBrief
    score: float
    content_score: float
    name_score: float
    structure_score: float
    reason: dict = Field(default_factory=dict)


class LibraryDocumentDetail(LibraryDocumentBrief):
    versions: list[LibraryVersionOut] = Field(default_factory=list)
    events: list["LibraryEventOut"] = Field(default_factory=list)


class LibraryEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    message: str
    meta: dict | None = None
    actor: UserBrief | None = None
    version: LibraryVersionOut | None = None
    created_at: datetime


class LibraryUploadDraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: str
    project_id: int | None = None
    project: ProjectOut | None = None
    filename: str
    title: str
    category: str
    extension: str
    size: int
    sha256: str
    status: LibraryUploadStatus
    candidate_document_id: int | None = None
    candidate_document: LibraryDocumentBrief | None = None
    resolved_document_id: int | None = None
    resolved_version_id: int | None = None
    match_score: float | None = None
    match_reason: dict | None = None
    error: str | None = None
    uploader: UserBrief | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def display_status(self) -> str:
        return {
            "processing": "处理中",
            "needs_confirmation": "待确认版本",
            "duplicate": "重复文件",
            "resolved": "已归档",
            "failed": "处理失败",
        }.get(self.status, self.status)


class LibraryUploadResult(BaseModel):
    draft: LibraryUploadDraftOut


class LibraryUploadResolveRequest(BaseModel):
    action: Literal["merge", "new_document", "ignore"]
    document_id: int | None = Field(default=None, description="merge 时的目标资料")
    title: str | None = Field(default=None, max_length=255, description="new_document 时的资料标题")


class LibraryDocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    project_id: int | None = None
    category: str | None = Field(default=None, min_length=1, max_length=32)
    description: str | None = None


class LibraryVersionCreate(BaseModel):
    version_note: str | None = Field(default=None, max_length=2000)


class LibraryPreviewOut(BaseModel):
    kind: Literal["pdf", "text", "markdown", "sheet", "unavailable"]
    filename: str
    content_type: str | None = None
    text: str | None = None
    sheets: list[dict] = Field(default_factory=list)
    file_url: str | None = None
    download_url: str | None = None
    locator_support: list[str] = Field(default_factory=list)
    ocr_used: bool = False
    warning: str | None = None


class LibraryLinkCreate(BaseModel):
    item_id: int
    version_id: int | None = None
    relation_type: LibraryRelationType = "evidence"
    locator: dict | None = None
    quote: str | None = Field(default=None, max_length=10000)
    note: str | None = Field(default=None, max_length=2000)


class LibraryLinkedItemOut(BaseModel):
    """记录依据面板只需要展示最小记录信息，避免 schema 循环引用。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: str
    type: str
    status: str
    project_id: int | None = None


class LibraryLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    version_id: int
    item_id: int
    relation_type: LibraryRelationType
    locator: dict | None = None
    quote: str | None = None
    note: str | None = None
    document: LibraryDocumentBrief | None = None
    version: LibraryVersionOut | None = None
    item: LibraryLinkedItemOut | None = None
    creator: UserBrief | None = None
    created_at: datetime


class LibraryImportParseRequest(BaseModel):
    version_id: int | None = None
    mode: str = Field(default="auto", pattern="^(auto|rule|ai)$")


class LibraryImportCommitRequest(DocumentCommitRequest):
    version_id: int | None = None
    relation_type: LibraryRelationType = "source"
    locator: dict | None = None
    quote: str | None = None


class LibraryImportParseOut(BaseModel):
    document_id: int
    version_id: int
    parse: DocumentParseResult


class LibraryDocumentHit(BaseModel):
    document: LibraryDocumentBrief
    version: LibraryVersionOut | None = None
    snippet: str | None = None
    locator: dict | None = None
    match_type: Literal["title", "filename", "keyword", "semantic"] = "keyword"
    score: float = 0.0
    ocr_used: bool = False


class LibrarySearchResult(BaseModel):
    items: list[LibraryDocumentHit] = Field(default_factory=list)
    total: int = 0
