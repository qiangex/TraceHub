"""资料上传接口模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.schemas.ledger.project import ProjectOut
from app.schemas.library.document import LibraryDocumentBrief
from app.schemas.system.user import UserBrief

LibraryUploadStatus = Literal[
    "processing",
    "needs_confirmation",
    "duplicate",
    "resolved",
    "failed",
]


class LibraryUploadDraftOut(BaseModel):
    """上传暂存出参。"""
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
        """对外展示的处理状态。"""
        return {
            "processing": "处理中",
            "needs_confirmation": "待确认版本",
            "duplicate": "重复文件",
            "resolved": "已归档",
            "failed": "处理失败",
        }.get(self.status, self.status)


class LibraryUploadResult(BaseModel):
    """上传草稿处理结果。"""
    draft: LibraryUploadDraftOut


class LibraryUploadResolveRequest(BaseModel):
    """上传草稿归并请求。"""
    action: Literal["merge", "new_document", "ignore"]
    document_id: int | None = Field(default=None, description="merge 时的目标资料")
    title: str | None = Field(default=None, max_length=255, description="new_document 时的资料标题")
