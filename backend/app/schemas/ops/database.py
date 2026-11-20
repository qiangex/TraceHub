"""数据库接口模型。"""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import OpsDatabaseStatus
from app.schemas.common import UpdateValue


class OpsDatabaseCreate(BaseModel):
    """新增数据库。"""

    model_config = ConfigDict(extra="forbid")

    server_id: int | None = None
    name: str = Field(min_length=1, max_length=128)
    db_type: str = Field(default="postgresql", max_length=32)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=5432, ge=1, le=65535)
    database_name: str = Field(min_length=1, max_length=128)
    username: str | None = Field(default=None, max_length=128)
    secret: str | None = Field(default=None, max_length=512)
    version: str | None = Field(default=None, max_length=64)
    purpose: str | None = Field(default=None, max_length=255)
    backup_policy: str | None = Field(default=None, max_length=255)
    last_backup_at: datetime | None = None
    status: OpsDatabaseStatus = OpsDatabaseStatus.RUNNING
    remark: str | None = None
    deployment_ids: list[int] = Field(default_factory=list)

    @field_validator("last_backup_at")
    @classmethod
    def _normalize_last_backup_at(cls, value: datetime | None) -> datetime | None:
        """浏览器的带时区时间统一转成数据库使用的 UTC 无时区时间。"""
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)


class OpsDatabaseUpdate(BaseModel):
    """更新数据库。"""

    model_config = ConfigDict(extra="forbid")

    server_id: int | None = None
    name: UpdateValue[str] = Field(default=None, min_length=1, max_length=128)
    db_type: UpdateValue[str] = Field(default=None, max_length=32)
    host: UpdateValue[str] = Field(default=None, min_length=1, max_length=255)
    port: UpdateValue[int] = Field(default=None, ge=1, le=65535)
    database_name: UpdateValue[str] = Field(default=None, min_length=1, max_length=128)
    username: str | None = Field(default=None, max_length=128)
    secret: str | None = Field(default=None, max_length=512)
    clear_secret: bool = False
    version: str | None = Field(default=None, max_length=64)
    purpose: str | None = Field(default=None, max_length=255)
    backup_policy: str | None = Field(default=None, max_length=255)
    last_backup_at: datetime | None = None
    status: UpdateValue[OpsDatabaseStatus] = None
    remark: str | None = None
    deployment_ids: list[int] | None = None

    @field_validator("last_backup_at")
    @classmethod
    def _normalize_last_backup_at(cls, value: datetime | None) -> datetime | None:
        """浏览器的带时区时间统一转成数据库使用的 UTC 无时区时间。"""
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)


class OpsDatabaseOut(BaseModel):
    """数据库出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    server_id: int | None = None
    name: str
    db_type: str
    host: str
    port: int
    database_name: str
    username: str | None = None
    has_secret: bool = False
    secret_masked: str | None = None
    secret_updated_at: datetime | None = None
    version: str | None = None
    purpose: str | None = None
    backup_policy: str | None = None
    last_backup_at: datetime | None = None
    status: OpsDatabaseStatus
    remark: str | None = None
    deployment_ids: list[int] = Field(default_factory=list)
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class OpsDatabaseSecretOut(BaseModel):
    """数据库密码明文出参。"""

    database_id: int
    username: str | None = None
    secret: str
