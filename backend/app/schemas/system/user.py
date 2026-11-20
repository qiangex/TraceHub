"""成员模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UpdateValue


class UserBase(BaseModel):
    """用户基础字段。"""
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=1, max_length=64)
    email: str | None = None
    dept_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    job_title: str | None = Field(default=None, max_length=64)
    remark: str | None = Field(default=None, max_length=500)


class UserCreate(UserBase):
    """用户创建入参。"""
    password: str = Field(min_length=6, max_length=128)
    role_ids: list[int] = Field(default_factory=list)
    is_active: bool = True

    @field_validator("password")
    @classmethod
    def _validate_password_bytes(cls, value: str) -> str:
        """bcrypt 只接受 72 字节以内的输入，按 UTF-8 字节数提前拒绝。"""
        if len(value.encode("utf-8")) > 72:
            raise ValueError("密码过长，UTF-8 编码后不能超过 72 字节")
        return value


class UserUpdate(BaseModel):
    """用户更新入参。"""
    model_config = ConfigDict(extra="forbid")

    display_name: UpdateValue[str] = Field(default=None, max_length=64)
    email: str | None = None
    role_ids: list[int] | None = None
    dept_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    job_title: str | None = Field(default=None, max_length=64)
    remark: str | None = Field(default=None, max_length=500)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    is_active: UpdateValue[bool] = None

    @field_validator("password")
    @classmethod
    def _validate_password_bytes(cls, value: str | None) -> str | None:
        """bcrypt 只接受 72 字节以内的输入，按 UTF-8 字节数提前拒绝。"""
        if value is not None and len(value.encode("utf-8")) > 72:
            raise ValueError("密码过长，UTF-8 编码后不能超过 72 字节")
        return value


class UserRoleBrief(BaseModel):
    """用户角色摘要。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    role_key: str
    status: str


class UserOut(BaseModel):
    """用户出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    email: str | None = None
    dept_id: int | None = None
    dept_name: str | None = None
    phone_number: str | None = None
    job_title: str | None = None
    roles: list[UserRoleBrief] = Field(default_factory=list)
    avatar_url: str | None = None
    is_active: bool
    login_date: datetime | None = None
    remark: str | None = None
    created_at: datetime


class UserBrief(BaseModel):
    """下拉选择用的精简结构。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    dept_id: int | None = None
    dept_name: str | None = None
    is_active: bool
