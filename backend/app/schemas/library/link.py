"""资料与记录关联接口模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.library.document import LibraryDocumentBrief
from app.schemas.library.version import LibraryVersionOut
from app.schemas.system.user import UserBrief

LibraryRelationType = Literal["source", "evidence", "related"]


class LibraryLinkCreate(BaseModel):
    """资料关联创建入参。"""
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
    """资料关联出参。"""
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
