"""标签模型。"""

from pydantic import BaseModel, ConfigDict, Field


class TagCreate(BaseModel):
    """标签创建入参。"""
    name: str = Field(min_length=1, max_length=64)
    color: str = "#409EFF"


class TagUpdate(BaseModel):
    """标签更新入参。"""
    name: str | None = Field(default=None, min_length=1, max_length=64)
    color: str | None = None


class TagOut(BaseModel):
    """标签出参。"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str
