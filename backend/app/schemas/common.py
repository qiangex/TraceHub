"""通用响应结构。"""

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field


class Page[T](BaseModel):
    """分页容器。使用 PEP 695 泛型语法（Python 3.12+，Pydantic 2.9+ 支持）。"""

    items: list[T]
    total: int
    page: int
    page_size: int = Field(serialization_alias="pageSize")

    model_config = {"populate_by_name": True}

    @property
    def pages(self) -> int:
        """总页数。"""
        if self.page_size <= 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size


class Message(BaseModel):
    """通用消息。"""
    detail: str


def require_update_value(value: object) -> object:
    """拒绝更新字段显式传入空值，省略字段仍保留原值。"""
    if value is None:
        raise ValueError("该字段不能为空，请省略不需要修改的字段")
    return value


# Pydantic 默认不校验未提供的默认值，显式 null 才会触发此校验。
type UpdateValue[Value] = Annotated[Value | None, BeforeValidator(require_update_value)]
