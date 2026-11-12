"""SQLAlchemy 自定义类型。"""

import json

from sqlalchemy.types import UserDefinedType


class VectorType(UserDefinedType):
    """只声明 pgvector 类型，避免把向量当成 JSON 在 Python 侧全量读出来。"""

    cache_ok = True

    def __init__(self, dimensions: int):
        """记录向量维度。"""
        self.dimensions = dimensions

    def get_col_spec(self, **_: object) -> str:
        """返回 PostgreSQL 的向量列定义。"""
        return f"vector({self.dimensions})"

    def bind_processor(self, dialect):
        """把 Python 列表编码为 pgvector 可接收的文本。"""
        del dialect
        return lambda value: json.dumps(value) if value is not None else None

    def result_processor(self, dialect, coltype):
        """把数据库返回值转换为浮点列表。"""
        del dialect, coltype

        def process(value: object) -> list[float] | None:
            """把数据库原始值转换为浮点列表。"""
            if value is None:
                return None
            if isinstance(value, list):
                return [float(item) for item in value]
            return [float(item) for item in str(value).strip("[]").split(",") if item.strip()]

        return process
