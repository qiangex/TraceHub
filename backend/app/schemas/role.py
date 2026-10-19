"""角色入参与出参。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RoleBase(BaseModel):
    role_name: str = Field(min_length=1, max_length=64)
    role_key: str = Field(min_length=1, max_length=64, pattern="^[a-zA-Z][a-zA-Z0-9_-]*$")
    role_sort: int = 0
    data_scope: str = Field(default="1", pattern="^[1-6]$")
    menu_check_strictly: bool = True
    dept_check_strictly: bool = True
    status: str = Field(default="0", pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class RoleCreate(RoleBase):
    """新增角色。"""

    menu_ids: list[int] = Field(default_factory=list)
    dept_ids: list[int] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    role_name: str | None = Field(default=None, min_length=1, max_length=64)
    role_key: str | None = Field(default=None, min_length=1, max_length=64, pattern="^[a-zA-Z][a-zA-Z0-9_-]*$")
    role_sort: int | None = None
    data_scope: str | None = Field(default=None, pattern="^[1-6]$")
    menu_check_strictly: bool | None = None
    dept_check_strictly: bool | None = None
    status: str | None = Field(default=None, pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)
    menu_ids: list[int] | None = None
    dept_ids: list[int] | None = None


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    role_key: str
    role_sort: int
    data_scope: str
    menu_check_strictly: bool
    dept_check_strictly: bool
    status: str
    is_builtin: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime
    user_count: int = 0


class RoleDetail(RoleOut):
    menu_ids: list[int] = Field(default_factory=list)
    dept_ids: list[int] = Field(default_factory=list)


class RoleBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    role_key: str


class RoleMenuUpdate(BaseModel):
    menu_ids: list[int] = Field(default_factory=list)
