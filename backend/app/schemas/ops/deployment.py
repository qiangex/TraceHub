"""程序部署接口模型。"""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import OpsDeploymentStatus
from app.schemas.common import UpdateValue


class OpsDeploymentCreate(BaseModel):
    """新增程序部署。"""

    model_config = ConfigDict(extra="forbid")

    app_name: str = Field(min_length=1, max_length=128)
    app_version: str | None = Field(default=None, max_length=64)
    install_path: str | None = Field(default=None, max_length=512)
    deployer_id: int | None = None
    deployed_at: datetime | None = None
    status: OpsDeploymentStatus = OpsDeploymentStatus.RUNNING
    remark: str | None = None
    database_ids: list[int] = Field(default_factory=list)

    @field_validator("deployed_at")
    @classmethod
    def _normalize_deployed_at(cls, value: datetime | None) -> datetime | None:
        """浏览器的带时区时间统一转成数据库使用的 UTC 无时区时间。"""
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)


class OpsDeploymentUpdate(BaseModel):
    """更新程序部署。"""

    model_config = ConfigDict(extra="forbid")

    app_name: UpdateValue[str] = Field(default=None, min_length=1, max_length=128)
    app_version: str | None = Field(default=None, max_length=64)
    install_path: str | None = Field(default=None, max_length=512)
    deployer_id: int | None = None
    deployed_at: datetime | None = None
    status: UpdateValue[OpsDeploymentStatus] = None
    remark: str | None = None
    database_ids: list[int] | None = None

    @field_validator("deployed_at")
    @classmethod
    def _normalize_deployed_at(cls, value: datetime | None) -> datetime | None:
        """浏览器的带时区时间统一转成数据库使用的 UTC 无时区时间。"""
        if value is None or value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)


class OpsDeploymentOut(BaseModel):
    """程序部署出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    server_id: int
    app_name: str
    app_version: str | None = None
    install_path: str | None = None
    deployer_id: int | None = None
    deployer_name: str | None = None
    deployed_at: datetime | None = None
    status: OpsDeploymentStatus
    remark: str | None = None
    database_ids: list[int] = Field(default_factory=list)
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
