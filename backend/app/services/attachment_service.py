"""附件文件的统一落盘与数据库记录。"""

import logging
import shutil
import uuid
from collections.abc import Iterable
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Attachment, Item, User

logger = logging.getLogger(__name__)


def storage_root() -> Path:
    root = Path(settings.storage_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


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
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )

    safe_name = Path(filename or "").name or "attachment"
    suffix = Path(safe_name).suffix
    storage_key = f"{item.id}/{uuid.uuid4().hex}{suffix}"
    target = storage_root() / storage_key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)

    attachment = Attachment(
        item_id=item.id,
        uploader_id=actor.id,
        filename=safe_name,
        storage_key=storage_key,
        content_type=content_type,
        size=len(content),
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


def delete_item_storage(item_ids: Iterable[int]) -> None:
    """删除记录目录及其中所有附件文件；记录已提交删除后再调用。"""
    root = storage_root()
    for item_id in set(item_ids):
        directory = root / str(item_id)
        try:
            shutil.rmtree(directory)
        except FileNotFoundError:
            continue
        except OSError:
            # 文件清理失败不能把已经完成的数据库删除回滚成 500，留日志供后续巡检。
            logger.warning("清理附件目录失败: %s", directory, exc_info=True)
