"""代码仓库、提交记录与 SVN 接入模型。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.item import ItemBrief


class RepositoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    repository_key: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")
    provider: Literal["svn"] = "svn"
    svn_url: str | None = Field(default=None, max_length=512)
    svn_username: str | None = Field(default=None, max_length=128)
    project_id: int | None = None
    include_paths: list[str] = Field(default_factory=list, max_length=100)
    exclude_paths: list[str] = Field(default_factory=list, max_length=100)
    is_active: bool = True

    @field_validator("repository_key")
    @classmethod
    def _normalize_key(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("svn_username")
    @classmethod
    def _normalize_svn_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("include_paths", "exclude_paths")
    @classmethod
    def _clean_paths(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value.strip()]


class RepositoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    svn_url: str | None = Field(default=None, max_length=512)
    svn_username: str | None = Field(default=None, max_length=128)
    project_id: int | None = None
    include_paths: list[str] | None = Field(default=None, max_length=100)
    exclude_paths: list[str] | None = Field(default=None, max_length=100)
    is_active: bool | None = None

    @field_validator("svn_username")
    @classmethod
    def _normalize_svn_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("include_paths", "exclude_paths")
    @classmethod
    def _clean_paths(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        return [value.strip() for value in values if value.strip()]


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    repository_key: str
    provider: str
    svn_url: str | None = None
    svn_username: str | None = None
    project_id: int | None = None
    project_name: str | None = None
    include_paths: list[str] = Field(default_factory=list)
    exclude_paths: list[str] = Field(default_factory=list)
    last_synced_revision: int
    last_synced_at: datetime | None = None
    last_error: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SvnPathIn(BaseModel):
    action: str = Field(min_length=1, max_length=8, description="变更类型：A / M / D / R")
    path: str = Field(min_length=1, max_length=1000)
    added_lines: int | None = Field(default=None, ge=0)
    deleted_lines: int | None = Field(default=None, ge=0)
    binary: bool = False


class SvnRevisionIn(BaseModel):
    """SVN post-commit 钩子或其他同步器上报的一次 revision。"""

    repository_key: str = Field(min_length=1, max_length=64)
    revision: int = Field(ge=1)
    author: str = Field(min_length=1, max_length=128)
    committed_at: datetime
    message: str = Field(default="", max_length=8000)
    paths: list[SvnPathIn] = Field(default_factory=list, max_length=1000)
    stats_complete: bool | None = Field(
        default=None,
        description="钩子是否完整统计了增删行数；不传时按 paths 中的行数是否齐全推断",
    )

    @field_validator("repository_key")
    @classmethod
    def _normalize_key(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("author")
    @classmethod
    def _normalize_author(cls, value: str) -> str:
        return value.strip()


class SvnRevisionResult(BaseModel):
    repository_id: int
    repository_key: str
    revision: int
    commit_id: int
    duplicate: bool = False
    linked: list[str] = Field(default_factory=list)


class SvnSyncFailureIn(BaseModel):
    """SVN 钩子上报失败时回传的原因，落到仓库的 last_error 上供页面展示。"""

    repository_key: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=1000, description="svnlook、上报或网络失败的可读描述")

    @field_validator("repository_key")
    @classmethod
    def _normalize_key(cls, value: str) -> str:
        return value.strip().lower()


class SvnSyncFailureResult(BaseModel):
    recorded: bool = Field(description="是否找到了对应仓库并记录了失败原因")
    repository_key: str


class CodeCommitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    repository_name: str
    revision: int
    revision_label: str
    author_name: str
    committed_at: datetime
    message: str
    changed_files: int
    added_lines: int
    deleted_lines: int
    binary_files: int
    stats_complete: bool
    items: list[ItemBrief] = Field(default_factory=list)


class DevelopmentStats(BaseModel):
    """周报里的代码与工时事实，不包含 AI 推断。"""

    revisions: int = 0
    active_users: int = 0
    changed_files: int = 0
    added_lines: int = 0
    deleted_lines: int = 0
    binary_files: int = 0
    linked_items: int = 0
    worklog_days: float = 0
