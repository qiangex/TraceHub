"""附件文件的统一落盘与数据库记录。"""

import logging
from collections.abc import Iterable
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import attachment_key, attachment_prefix, get_storage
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
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise
    db.refresh(attachment)
    return attachment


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
