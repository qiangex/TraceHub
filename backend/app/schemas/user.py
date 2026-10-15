"""成员模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole


class UserBase(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=1, max_length=64)
    email: str | None = None
    role: UserRole = UserRole.MEMBER


class UserCreate(UserBase):
    password: str = Field(min_length=6, max_length=128)


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=64)
    email: str | None = None
    role: UserRole | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)
    is_active: bool | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    email: str | None = None
    role: UserRole
    avatar_url: str | None = None
    is_active: bool
    created_at: datetime


class UserBrief(BaseModel):
    """下拉选择用的精简结构。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
