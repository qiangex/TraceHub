"""菜单入参与出参。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MenuBase(BaseModel):
    parent_id: int | None = None
    menu_name: str = Field(min_length=1, max_length=64)
    order_num: int = 0
    path: str | None = Field(default=None, max_length=200)
    route_name: str | None = Field(default=None, max_length=100)
    component: str | None = Field(default=None, max_length=255)
    query_param: str | None = Field(default=None, max_length=255)
    is_frame: str = Field(default="N", pattern="^[YN]$")
    is_cache: str = Field(default="Y", pattern="^[YN]$")
    menu_type: str = Field(pattern="^[MCF]$")
    visible: str = Field(default="0", pattern="^[01]$")
    status: str = Field(default="0", pattern="^[01]$")
    perms: str | None = Field(default=None, max_length=100)
    icon: str | None = Field(default=None, max_length=100)
    active_menu: str | None = Field(default=None, max_length=255)
    remark: str | None = Field(default=None, max_length=500)


class MenuCreate(MenuBase):
    """新增菜单。"""

    is_builtin: bool = False


class MenuUpdate(BaseModel):
    parent_id: int | None = None
    menu_name: str | None = Field(default=None, min_length=1, max_length=64)
    order_num: int | None = None
    path: str | None = Field(default=None, max_length=200)
    route_name: str | None = Field(default=None, max_length=100)
    component: str | None = Field(default=None, max_length=255)
    query_param: str | None = Field(default=None, max_length=255)
    is_frame: str | None = Field(default=None, pattern="^[YN]$")
    is_cache: str | None = Field(default=None, pattern="^[YN]$")
    menu_type: str | None = Field(default=None, pattern="^[MCF]$")
    visible: str | None = Field(default=None, pattern="^[01]$")
    status: str | None = Field(default=None, pattern="^[01]$")
    perms: str | None = Field(default=None, max_length=100)
    icon: str | None = Field(default=None, max_length=100)
    active_menu: str | None = Field(default=None, max_length=255)
    remark: str | None = Field(default=None, max_length=500)


class MenuOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None = None
    menu_name: str
    order_num: int
    path: str | None = None
    route_name: str | None = None
    component: str | None = None
    query_param: str | None = None
    is_frame: str
    is_cache: str
    menu_type: str
    visible: str
    status: str
    perms: str | None = None
    icon: str | None = None
    active_menu: str | None = None
    is_builtin: bool
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class MenuNode(MenuOut):
    children: list["MenuNode"] = Field(default_factory=list)


MenuNode.model_rebuild()
