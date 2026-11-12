"""资料库路由共享的菜单、分页参数与上传读取。"""

from typing import Annotated

from fastapi import HTTPException, Query, UploadFile
from fastapi import status as http_status

from app.core.config import settings

LIBRARY_READ_MENUS = (
    "library_documents",
    "library_imports",
    "ledger_items",
    "search",
    "ledger_board",
    "inbox",
    "summary_worklogs",
)
LIBRARY_WRITE_MENUS = (
    "library_documents",
    "library_imports",
    "ledger_items",
    "ledger_board",
    "inbox",
)
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


def read_upload(file: UploadFile) -> bytes:
    """在进入业务层前限制读取量，避免超大请求先把 API 内存打满。"""
    limit = settings.max_upload_mb * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while chunk := file.file.read(min(1024 * 1024, limit - total + 1)):
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=http_status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"文件超过 {settings.max_upload_mb}MB 限制",
            )
        chunks.append(chunk)
    return b"".join(chunks)
