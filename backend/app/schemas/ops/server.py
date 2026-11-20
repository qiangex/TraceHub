"""服务器接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OpsEnvironmentType, OpsServerStatus
from app.schemas.common import UpdateValue


class OpsServerCreate(BaseModel):
    """新增服务器。"""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    environment_type: OpsEnvironmentType = OpsEnvironmentType.PRODUCTION
    server_type: str = Field(default="vm", max_length=24)
    host: str = Field(min_length=1, max_length=255)
    ssh_port: int = Field(default=22, ge=1, le=65535)
    os: str | None = Field(default=None, max_length=128)
    login_username: str | None = Field(default=None, max_length=128)
    secret: str | None = Field(default=None, max_length=512)
    status: OpsServerStatus = OpsServerStatus.RUNNING
    remark: str | None = None


class OpsServerUpdate(BaseModel):
    """更新服务器。"""

    model_config = ConfigDict(extra="forbid")

    name: UpdateValue[str] = Field(default=None, min_length=1, max_length=128)
    environment_type: UpdateValue[OpsEnvironmentType] = None
    server_type: UpdateValue[str] = Field(default=None, max_length=24)
    host: UpdateValue[str] = Field(default=None, min_length=1, max_length=255)
    ssh_port: UpdateValue[int] = Field(default=None, ge=1, le=65535)
    os: str | None = Field(default=None, max_length=128)
    login_username: str | None = Field(default=None, max_length=128)
    secret: str | None = Field(default=None, max_length=512)
    clear_secret: bool = False
    status: UpdateValue[OpsServerStatus] = None
    remark: str | None = None


class OpsServerOut(BaseModel):
    """服务器出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    name: str
    environment_type: OpsEnvironmentType
    server_type: str
    host: str
    ssh_port: int
    os: str | None = None
    login_username: str | None = None
    has_secret: bool = False
    secret_masked: str | None = None
    secret_updated_at: datetime | None = None
    status: OpsServerStatus
    remark: str | None = None
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class OpsServerSecretOut(BaseModel):
    """服务器密码明文出参。"""

    server_id: int
    username: str | None = None
    secret: str
