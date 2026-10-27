"""代码仓库、手动拉取与提交记录模型。"""

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from app.schemas.item import ItemBrief

SVN_URL_SCHEMES = frozenset({"svn", "svn+ssh", "http", "https", "file"})


class RepositoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    provider: Literal["svn"] = "svn"
    svn_url: str | None = Field(default=None, max_length=512)
    svn_username: str | None = Field(default=None, max_length=128)
    svn_password: SecretStr | None = Field(default=None, max_length=256, repr=False)
    project_id: int | None = None
    include_paths: list[str] = Field(default_factory=list, max_length=100)
    exclude_paths: list[str] = Field(default_factory=list, max_length=100)
    is_active: bool = True

    @field_validator("svn_username")
    @classmethod
    def _normalize_svn_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("svn_url")
    @classmethod
    def _normalize_svn_url(cls, value: str | None) -> str | None:
        return _validate_svn_url(value)

    @field_validator("svn_password")
    @classmethod
    def _clean_svn_password(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value():
            return None
        return value

    @field_validator("include_paths", "exclude_paths")
    @classmethod
    def _clean_paths(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value.strip()]


class RepositoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    svn_url: str | None = Field(default=None, max_length=512)
    svn_username: str | None = Field(default=None, max_length=128)
    svn_password: SecretStr | None = Field(default=None, max_length=256, repr=False)
    clear_svn_password: bool = False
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

    @field_validator("svn_url")
    @classmethod
    def _normalize_svn_url(cls, value: str | None) -> str | None:
        return _validate_svn_url(value)

    @field_validator("svn_password")
    @classmethod
    def _clean_svn_password(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value():
            return None
        return value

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
    provider: str
    svn_url: str | None = None
    svn_username: str | None = None
    has_svn_password: bool
    project_id: int | None = None
    project_name: str | None = None
    include_paths: list[str] = Field(default_factory=list)
    exclude_paths: list[str] = Field(default_factory=list)
    last_synced_revision: int
    last_synced_at: datetime | None = None
    last_error: str | None = None
    sync_status: str
    sync_target_revision: int
    sync_total_revisions: int
    sync_processed_revisions: int
    sync_imported: int
    sync_duplicates: int
    sync_linked_items: int
    sync_started_at: datetime | None = None
    sync_finished_at: datetime | None = None
    sync_message: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SvnPathData(BaseModel):
    action: str = Field(min_length=1, max_length=8, description="变更类型：A / M / D / R")
    path: str = Field(min_length=1, max_length=1000)
    added_lines: int | None = Field(default=None, ge=0)
    deleted_lines: int | None = Field(default=None, ge=0)
    binary: bool = False


class SvnRevisionData(BaseModel):
    """从 SVN 读取并规范化后的一次 revision。"""

    revision: int = Field(ge=1)
    author: str = Field(min_length=1, max_length=128)
    committed_at: datetime
    message: str = Field(default="", max_length=8000)
    paths: list[SvnPathData] = Field(default_factory=list)
    stats_complete: bool | None = Field(
        default=None,
        description="是否完整统计了增删行数；不传时按 paths 中的行数是否齐全推断",
    )

    @field_validator("author")
    @classmethod
    def _normalize_author(cls, value: str) -> str:
        return value.strip()


class RepositorySyncOut(BaseModel):
    """异步拉取任务的当前状态。"""

    model_config = ConfigDict(from_attributes=True)

    repository_id: int
    status: str
    target_revision: int
    total_revisions: int
    processed_revisions: int
    imported: int
    duplicates: int
    linked_items: int
    last_synced_revision: int
    last_synced_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    message: str | None = None
    error: str | None = None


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


class CodeCommitDetailOut(CodeCommitOut):
    """提交详情；diff 在打开详情时按需从 SVN 读取。"""

    changed_paths: list[SvnPathData] = Field(default_factory=list)
    diff: str | None = None
    diff_truncated: bool = False
    diff_error: str | None = None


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


def _validate_svn_url(value: str | None) -> str | None:
    """只接受 SVN 官方支持的 URL 形式，避免把普通字符串当命令行目标。"""
    if value is None:
        return None
    url = value.strip()
    if not url:
        return None
    scheme = urlparse(url).scheme.lower()
    if scheme not in SVN_URL_SCHEMES:
        allowed = " / ".join(sorted(SVN_URL_SCHEMES))
        raise ValueError(f"SVN 地址必须以 {allowed} 开头")
    return url
