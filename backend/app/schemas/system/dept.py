"""部门入参与出参。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import UpdateValue


class DeptBase(BaseModel):
    """部门基础字段。"""
    parent_id: int | None = None
    dept_name: str = Field(min_length=1, max_length=64)
    order_num: int = 0
    leader_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    status: str = Field(default="0", pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class DeptCreate(DeptBase):
    """新增部门。"""


class DeptUpdate(BaseModel):
    """部门更新入参。"""
    parent_id: int | None = None
    dept_name: UpdateValue[str] = Field(default=None, min_length=1, max_length=64)
    order_num: UpdateValue[int] = None
    leader_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    status: UpdateValue[str] = Field(default=None, pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class DeptOut(BaseModel):
    """部门出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None = None
    ancestors: str = ""
    dept_name: str
    order_num: int
    leader_id: int | None = None
    leader_name: str | None = None
    phone_number: str | None = None
    status: str
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class DeptNode(DeptOut):
    """部门树节点。"""
    user_count: int = 0
    children: list["DeptNode"] = Field(default_factory=list)


class DeptBrief(BaseModel):
    """部门下拉与树选择使用的精简结构。"""

    id: int
    parent_id: int | None = None
    dept_name: str
    status: str
    children: list["DeptBrief"] = Field(default_factory=list)


DeptNode.model_rebuild()
DeptBrief.model_rebuild()
