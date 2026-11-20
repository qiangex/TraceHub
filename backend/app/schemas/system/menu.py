"""菜单入参与出参。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UpdateValue


class MenuBase(BaseModel):
    """菜单基础字段。"""
    model_config = ConfigDict(extra="forbid")

    parent_id: int | None = None
    menu_name: str = Field(min_length=1, max_length=64)
    order_num: int = 0
    path: str | None = Field(default=None, max_length=200)
    route_name: str | None = Field(default=None, max_length=100)
    component: str | None = Field(default=None, max_length=255)
    query_param: str | None = Field(default=None, max_length=255)
    is_cache: str = Field(default="Y", pattern="^[YN]$")
    menu_type: str = Field(pattern="^[MCF]$")
    visible: str = Field(default="0", pattern="^[01]$")
    status: str = Field(default="0", pattern="^[01]$")
    perms: str | None = Field(default=None, max_length=100)
    icon: str | None = Field(default=None, max_length=100, pattern=r"^[a-z0-9-]+:[a-z0-9-]+$")
    active_menu: str | None = Field(default=None, max_length=255)
    remark: str | None = Field(default=None, max_length=500)


class MenuCreate(MenuBase):
    """新增菜单。"""


class MenuUpdate(BaseModel):
    """菜单更新入参。"""
    model_config = ConfigDict(extra="forbid")

    parent_id: int | None = None
    menu_name: UpdateValue[str] = Field(default=None, min_length=1, max_length=64)
    order_num: UpdateValue[int] = None
    path: str | None = Field(default=None, max_length=200)
    route_name: str | None = Field(default=None, max_length=100)
    component: str | None = Field(default=None, max_length=255)
    query_param: str | None = Field(default=None, max_length=255)
    is_cache: UpdateValue[str] = Field(default=None, pattern="^[YN]$")
    menu_type: UpdateValue[str] = Field(default=None, pattern="^[MCF]$")
    visible: UpdateValue[str] = Field(default=None, pattern="^[01]$")
    status: UpdateValue[str] = Field(default=None, pattern="^[01]$")
    perms: str | None = Field(default=None, max_length=100)
    icon: str | None = Field(default=None, max_length=100, pattern=r"^[a-z0-9-]+:[a-z0-9-]+$")
    active_menu: str | None = Field(default=None, max_length=255)
    remark: str | None = Field(default=None, max_length=500)


class MenuCascadeDelete(BaseModel):
    """级联删除选中的菜单及其全部子菜单。"""

    menu_ids: list[int] = Field(min_length=1)


class MenuOut(BaseModel):
    """菜单出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None = None
    menu_name: str
    order_num: int
    path: str | None = None
    route_name: str | None = None
    component: str | None = None
    query_param: str | None = None
    is_cache: str
    menu_type: str
    visible: str
    status: str
    perms: str | None = None
    icon: str | None = None
    active_menu: str | None = None
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class MenuNode(MenuOut):
    """菜单树节点。"""
    children: list["MenuNode"] = Field(default_factory=list)


MenuNode.model_rebuild()
