"""角色入参与出参。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UpdateValue


class RoleBase(BaseModel):
    """角色基础字段。"""
    model_config = ConfigDict(extra="forbid")

    role_name: str = Field(min_length=1, max_length=64)
    role_sort: int = 0
    status: str = Field(default="0", pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class RoleCreate(RoleBase):
    """新增角色。

    角色创建只写基础信息；菜单和数据权限必须走独立的权限分配接口，
    避免只有“新增角色”权限的账号在创建请求里夹带授权。
    """


class RoleUpdate(BaseModel):
    """角色更新入参。"""
    model_config = ConfigDict(extra="forbid")

    role_name: UpdateValue[str] = Field(default=None, min_length=1, max_length=64)
    role_sort: UpdateValue[int] = None
    status: UpdateValue[str] = Field(default=None, pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class RoleOut(BaseModel):
    """角色出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    role_key: str
    role_sort: int
    data_scope: str
    menu_check_strictly: bool
    dept_check_strictly: bool
    status: str
    remark: str | None = None
    created_at: datetime
    updated_at: datetime
    user_count: int = 0


class RoleDetail(RoleOut):
    """角色详情出参。"""
    menu_ids: list[int] = Field(default_factory=list)
    dept_ids: list[int] = Field(default_factory=list)


class RoleBrief(BaseModel):
    """角色摘要出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    role_key: str
    status: str


class RolePermissionUpdate(BaseModel):
    """角色菜单与数据权限的完整配置。"""

    data_scope: str = Field(default="1", pattern="^[1-6]$")
    menu_check_strictly: bool = True
    dept_check_strictly: bool = True
    menu_ids: list[int] = Field(default_factory=list)
    dept_ids: list[int] = Field(default_factory=list)


class RoleUserUpdate(BaseModel):
    """角色成员同步请求。"""
    user_ids: list[int] = Field(default_factory=list)
