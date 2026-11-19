"""附件文件的统一落盘与数据库记录。"""

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.preview import build_preview_payload
from app.core.storage import FilePayload, attachment_key, attachment_prefix, content_disposition, get_storage
from app.models import Attachment, Item, User

logger = logging.getLogger(__name__)


def create_attachment(
    db: Session,
    item: Item,
    actor: User,
    *,
    filename: str,
    content: bytes,
    content_type: str | None,
    commit: bool = True,
) -> Attachment:
    """写入附件文件；调用方负责时间线文案和最终返回。"""
    if len(content) / 1024 / 1024 > settings.max_upload_mb:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )

    safe_name = Path(filename or "").name or "attachment"
    suffix = Path(safe_name).suffix
    storage_key = attachment_key(item.id, suffix)
    storage = get_storage()
    storage.write_bytes(storage_key, content)

    attachment = Attachment(
        item_id=item.id,
        uploader_id=actor.id,
        filename=safe_name,
        storage_key=storage_key,
        content_type=content_type,
        size=len(content),
    )
    db.add(attachment)
    try:
        if commit:
            db.commit()
        else:
            db.flush()
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise
    db.refresh(attachment)
    return attachment


def create_attachment_from_upload(
    db: Session,
    item: Item,
    actor: User,
    *,
    filename: str,
    content_type: str | None,
    stream: BinaryIO,
) -> Attachment:
    """分块读取上传文件，避免大附件先完整进入进程内存。"""
    safe_name = Path(filename or "").name or "attachment"
    storage_key = attachment_key(item.id, Path(safe_name).suffix)
    storage = get_storage()
    limit = settings.max_upload_mb * 1024 * 1024

    def chunks():
        """分块读取上传内容，并在写入存储前校验总大小。"""
        total = 0
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > limit:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"文件超过 {settings.max_upload_mb}MB 限制",
                )
            yield chunk

    size = storage.write_chunks(storage_key, chunks())
    attachment = Attachment(
        item_id=item.id,
        uploader_id=actor.id,
        filename=safe_name,
        storage_key=storage_key,
        content_type=content_type,
        size=size,
    )
    db.add(attachment)
    try:
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise
    db.refresh(attachment)
    return attachment


def get_attachment(db: Session, attachment_id: int) -> Attachment:
    """按 ID 读取附件。"""
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    return attachment


def build_download_file(attachment: Attachment) -> FilePayload:
    """构造附件下载内容与响应头。"""
    storage = get_storage()
    if not storage.exists(attachment.storage_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return FilePayload(
        chunks=storage.iter_bytes(attachment.storage_key),
        media_type=attachment.content_type or "application/octet-stream",
        headers={"Content-Disposition": content_disposition(attachment.filename)},
    )


def build_preview_file(attachment: Attachment) -> FilePayload:
    """构造可安全内嵌预览的附件内容与响应头。"""
    return build_preview_payload(
        storage_key=attachment.storage_key,
        filename=attachment.filename,
        content_type=attachment.content_type,
    )


def delete_attachment(db: Session, attachment: Attachment) -> None:
    """删除附件记录并清理文件。"""
    storage_key = attachment.storage_key
    db.delete(attachment)
    db.commit()
    delete_attachment_file(storage_key)


def delete_attachment_file(storage_key: str) -> None:
    """数据库删除完成后再清文件；失败只记日志，供后续巡检。"""
    try:
        get_storage().delete(storage_key)
    except Exception:
        logger.warning("清理附件文件失败: %s", storage_key, exc_info=True)


def delete_item_storage(item_ids: Iterable[int]) -> None:
    """删除记录目录及其中所有附件文件；记录已提交删除后再调用。"""
    storage = get_storage()
    for item_id in set(item_ids):
        try:
            storage.delete_prefix(attachment_prefix(item_id))
        except Exception:
            # 文件清理失败不能把已经完成的数据库删除回滚成 500，留日志供后续巡检。
            logger.warning("清理附件目录失败: item_id=%s", item_id, exc_info=True)
