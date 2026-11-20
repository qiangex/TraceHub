"""被运维单位接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import OpsUnitStatus
from app.schemas.common import UpdateValue
from app.schemas.ops.delete_request import OpsDeleteRequestOut
from app.schemas.system.user import UserBrief


class OpsUnitCreate(BaseModel):
    """创建被运维单位。"""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=255)
    short_name: str | None = Field(default=None, max_length=128)
    unit_type: str = Field(default="client", max_length=32)
    industry: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    status: OpsUnitStatus = OpsUnitStatus.ACTIVE
    dept_id: int | None = None
    owner_id: int | None = None
    contact_name: str | None = Field(default=None, max_length=64)
    contact_phone: str | None = Field(default=None, max_length=32)
    contact_email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=255)
    remark: str | None = None

    @field_validator("code", mode="before")
    @classmethod
    def _empty_code_to_none(cls, value: object) -> object:
        """空字符串按未填写处理。"""
        return None if value == "" else value


class OpsUnitUpdate(BaseModel):
    """更新被运维单位。"""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: UpdateValue[str] = Field(default=None, min_length=1, max_length=255)
    short_name: str | None = Field(default=None, max_length=128)
    unit_type: UpdateValue[str] = Field(default=None, max_length=32)
    industry: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    status: UpdateValue[OpsUnitStatus] = None
    dept_id: int | None = None
    owner_id: int | None = None
    contact_name: str | None = Field(default=None, max_length=64)
    contact_phone: str | None = Field(default=None, max_length=32)
    contact_email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=255)
    remark: str | None = None

    @field_validator("code", mode="before")
    @classmethod
    def _empty_code_to_none(cls, value: object) -> object:
        """空字符串按清空编码处理。"""
        return None if value == "" else value


class OpsLockRequest(BaseModel):
    """锁定单位。"""

    reason: str | None = Field(default=None, max_length=500)


class OpsUnlockRequest(BaseModel):
    """解锁单位。"""

    reason: str | None = Field(default=None, max_length=500)


class OpsUnitPurgeRequest(BaseModel):
    """彻底删除回收站单位。"""

    ids: list[int] = Field(default_factory=list, max_length=200)
    purge_all: bool = False

    @model_validator(mode="after")
    def _validate_scope(self) -> "OpsUnitPurgeRequest":
        """要求明确选择记录或明确清空回收站。"""
        if not self.ids and not self.purge_all:
            raise ValueError("请选择要彻底删除的单位，或确认清空回收站")
        if self.ids and self.purge_all:
            raise ValueError("不能同时指定单位 ID 和清空回收站")
        return self


class OpsPurgeResult(BaseModel):
    """彻底删除结果。"""

    purged: int
    missing: list[int] = Field(default_factory=list)


class OpsUnitBrief(BaseModel):
    """单位列表行。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str | None = None
    name: str
    short_name: str | None = None
    unit_type: str
    industry: str | None = None
    region: str | None = None
    status: OpsUnitStatus
    dept_id: int
    dept_name: str | None = None
    owner: UserBrief | None = None
    created_by_id: int | None = None
    is_locked: bool
    locked_at: datetime | None = None
    delete_requested_at: datetime | None = None
    deleted_at: datetime | None = None
    purge_after: datetime | None = None
    server_count: int = 0
    deployment_count: int = 0
    database_count: int = 0
    created_at: datetime
    updated_at: datetime


class OpsUnitDetail(OpsUnitBrief):
    """单位详情。"""

    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    address: str | None = None
    remark: str | None = None
    creator: UserBrief | None = None
    locked_by_id: int | None = None
    locker: UserBrief | None = None
    deleted_by_id: int | None = None
    deleter: UserBrief | None = None
    pending_delete_request: OpsDeleteRequestOut | None = None
