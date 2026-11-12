"""资料预览接口模型。"""

from typing import Literal

from pydantic import BaseModel, Field


class LibraryPreviewOut(BaseModel):
    """资料预览出参。"""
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
