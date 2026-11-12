"""SQLAlchemy 自定义类型。"""

import json

from sqlalchemy.types import UserDefinedType


class VectorType(UserDefinedType):
    """只声明 pgvector 类型，避免把向量当成 JSON 在 Python 侧全量读出来。"""

    cache_ok = True

    def __init__(self, dimensions: int):
        self.dimensions = dimensions

    def get_col_spec(self, **_: object) -> str:
        return f"vector({self.dimensions})"

    def bind_processor(self, dialect):
        del dialect
        return lambda value: json.dumps(value) if value is not None else None

    def result_processor(self, dialect, coltype):
        del dialect, coltype

        def process(value: object) -> list[float] | None:
            if value is None:
                return None
            if isinstance(value, list):
                return [float(item) for item in value]
            return [float(item) for item in str(value).strip("[]").split(",") if item.strip()]

        return process
