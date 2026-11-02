"""统一检索响应。"""

from pydantic import BaseModel, Field

from app.schemas.item import ItemBrief
from app.schemas.library import LibraryDocumentHit
from app.schemas.project import ProjectOut
from app.schemas.tag import TagOut


class ItemHit(BaseModel):
    item: ItemBrief
    snippet: str | None = None


class SearchResult(BaseModel):
    items: list[ItemHit] = Field(default_factory=list)
    documents: list[LibraryDocumentHit] = Field(default_factory=list)
    projects: list[ProjectOut] = Field(default_factory=list)
    tags: list[TagOut] = Field(default_factory=list)
    total: int = 0
    document_total: int = 0
