"""部门入参与出参。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DeptBase(BaseModel):
    parent_id: int | None = None
    dept_name: str = Field(min_length=1, max_length=64)
    order_num: int = 0
    leader_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    status: str = Field(default="0", pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class DeptCreate(DeptBase):
    """新增部门。"""


class DeptUpdate(BaseModel):
    parent_id: int | None = None
    dept_name: str | None = Field(default=None, min_length=1, max_length=64)
    order_num: int | None = None
    leader_id: int | None = None
    phone_number: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    status: str | None = Field(default=None, pattern="^[01]$")
    remark: str | None = Field(default=None, max_length=500)


class DeptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None = None
    ancestors: str = ""
    dept_name: str
    order_num: int
    leader_id: int | None = None
    leader_name: str | None = None
    phone_number: str | None = None
    email: str | None = None
    status: str
    remark: str | None = None
    created_at: datetime
    updated_at: datetime


class DeptNode(DeptOut):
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
