"""附件在线预览的类型白名单与安全响应构造。"""

from fastapi import HTTPException, status

from app.core.storage import FilePayload, content_disposition, get_storage

# 允许在浏览器内安全内嵌预览的类型；SVG、HTML 等可执行内容只能下载。
PREVIEW_TYPES = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/gif",
        "image/webp",
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "text/csv",
        "text/plain",
        "text/markdown",
    }
)


def build_preview_payload(*, storage_key: str, filename: str, content_type: str | None) -> FilePayload:
    """构造可安全内嵌预览的附件内容与响应头。"""
    normalized = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized not in PREVIEW_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="该文件类型不支持在线预览，请下载查看",
        )
    storage = get_storage()
    if not storage.exists(storage_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return FilePayload(
        chunks=storage.iter_bytes(storage_key),
        media_type=normalized,
        headers={
            "Content-Disposition": content_disposition(filename, inline=True),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )
