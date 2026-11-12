"""通用响应结构。"""

from pydantic import BaseModel, Field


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
