"""成员模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserBase(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=1, max_length=64)
    email: str | None = None
    dept_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    job_title: str | None = Field(default=None, max_length=64)
    remark: str | None = Field(default=None, max_length=500)


class UserCreate(UserBase):
    password: str = Field(min_length=6, max_length=128)
    role_ids: list[int] = Field(default_factory=list)


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=64)
    email: str | None = None
    role_ids: list[int] | None = None
    dept_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    job_title: str | None = Field(default=None, max_length=64)
    remark: str | None = Field(default=None, max_length=500)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    is_active: bool | None = None


class UserRoleBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    role_key: str


class UserOut(BaseModel):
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
