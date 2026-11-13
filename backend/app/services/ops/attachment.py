"""运维档案附件业务。"""

import hashlib
import logging
import mimetypes
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import DataScope, apply_ops_scope
from app.core.storage import get_storage, ops_attachment_key
from app.db.base import utcnow
from app.models import OpsAttachment, OpsUnit, User
from app.services.ops.change_log import add_action_log
from app.services.ops.unit.access import ensure_child_deletable, ensure_unit_editable
from app.services.ops.unit.query import get_unit

logger = logging.getLogger(__name__)

OPS_PREVIEW_TYPES = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/gif",
        "image/webp",
        "application/pdf",
        "text/plain",
        "text/markdown",
    }
)

OPS_UPLOAD_TYPES = OPS_PREVIEW_TYPES | frozenset(
    {
        "text/csv",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/zip",
        "application/x-7z-compressed",
        "application/x-rar-compressed",
        "application/x-tar",
        "application/gzip",
        "image/svg+xml",
        "text/html",
        "application/xhtml+xml",
    }
)

OPS_EXTRA_MIME_TYPES = {
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".csv": "text/csv",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".7z": "application/x-7z-compressed",
    ".rar": "application/x-rar-compressed",
    ".tar": "application/x-tar",
    ".gz": "application/gzip",
    ".svg": "image/svg+xml",
    ".html": "text/html",
    ".htm": "text/html",
    ".xhtml": "application/xhtml+xml",
}


def create_attachment_from_upload(
    db: Session,
    unit: OpsUnit,
    actor: User,
    *,
    filename: str,
    content_type: str | None,
    stream: BinaryIO,
) -> OpsAttachment:
    """分块保存附件，限制大小并计算 SHA-256。"""
    ensure_unit_editable(unit)
    safe_name = Path(filename or "").name or "attachment"
    normalized_type = normalize_upload_content_type(safe_name, content_type)
    storage_key = ops_attachment_key(unit.id, Path(safe_name).suffix)
    storage = get_storage()
    limit = settings.max_upload_mb * 1024 * 1024
    digest = hashlib.sha256()

    def chunks():
        """读取上传流并同步计算摘要。"""
        total = 0
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > limit:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"文件超过 {settings.max_upload_mb}MB 限制",
                )
            digest.update(chunk)
            yield chunk

    try:
        size = storage.write_chunks(storage_key, chunks())
    except Exception:
        storage.delete(storage_key)
        raise
    attachment = OpsAttachment(
        unit=unit,
        uploader_id=actor.id,
        filename=safe_name,
        storage_key=storage_key,
        content_type=normalized_type,
        size=size,
        sha256=digest.hexdigest(),
    )
    db.add(attachment)
    db.flush()
    add_action_log(
        db,
        unit,
        actor,
        entity_type="attachment",
        entity_id=attachment.id,
        entity_label=attachment.filename,
        action="attachment_add",
        label="上传附件",
    )
    db.commit()
    db.refresh(attachment)
    return attachment


def list_attachments(
    db: Session,
    unit_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> list[OpsAttachment]:
    """查询单位附件；父单位在回收站时仍返回其关联数据。"""
    get_unit(db, unit_id, data_scope, include_deleted=True)
    stmt = (
        select(OpsAttachment)
        .where(OpsAttachment.unit_id == unit_id)
        .order_by(OpsAttachment.created_at.desc(), OpsAttachment.id.desc())
    )
    if not include_deleted:
        stmt = stmt.where(OpsAttachment.deleted_at.is_(None))
    return list(db.execute(stmt).scalars())


def get_attachment(
    db: Session,
    attachment_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> OpsAttachment:
    """读取附件并校验单位数据范围。"""
    stmt = (
        select(OpsAttachment)
        .join(OpsUnit, OpsUnit.id == OpsAttachment.unit_id)
        .where(OpsAttachment.id == attachment_id)
    )
    stmt = apply_ops_scope(stmt, data_scope)
    if not include_deleted:
        stmt = stmt.where(OpsAttachment.deleted_at.is_(None))
    attachment = db.execute(stmt).unique().scalar_one_or_none()
    if attachment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件不存在")
    return attachment


def delete_attachment(
    db: Session,
    attachment: OpsAttachment,
    actor: User,
    data_scope: DataScope | None,
) -> None:
    """软删除附件。"""
    unit = get_unit(db, attachment.unit_id, data_scope)
    ensure_child_deletable(db, unit, actor)
    attachment.deleted_at = utcnow()
    attachment.deleted_by_id = actor.id
    add_action_log(
        db,
        unit,
        actor,
        entity_type="attachment",
        entity_id=attachment.id,
        entity_label=attachment.filename,
        action="attachment_remove",
        label="删除附件",
    )
    db.commit()


def restore_attachment(
    db: Session,
    attachment: OpsAttachment,
    actor: User,
    data_scope: DataScope | None,
) -> OpsAttachment:
    """恢复附件。"""
    unit = get_unit(db, attachment.unit_id, data_scope)
    ensure_unit_editable(unit)
    if attachment.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="附件不在回收站")
    attachment.deleted_at = None
    attachment.deleted_by_id = None
    add_action_log(
        db,
        unit,
        actor,
        entity_type="attachment",
        entity_id=attachment.id,
        entity_label=attachment.filename,
        action="attachment_restore",
        label="恢复附件",
    )
    db.commit()
    db.refresh(attachment)
    return attachment


def delete_attachment_file(storage_key: str) -> None:
    """数据库删除完成后清理附件文件。"""
    try:
        get_storage().delete(storage_key)
    except Exception:
        logger.warning("清理运维档案附件失败: %s", storage_key, exc_info=True)


def normalize_upload_content_type(filename: str, content_type: str | None) -> str:
    """校验上传类型；浏览器给出 octet-stream 时再按扩展名推断。"""
    normalized = (content_type or "").split(";", 1)[0].strip().lower()
    suffix = Path(filename).suffix.lower()
    if normalized in {"", "application/octet-stream"}:
        normalized = OPS_EXTRA_MIME_TYPES.get(suffix) or mimetypes.guess_type(filename)[0] or normalized
    if normalized not in OPS_UPLOAD_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="不支持该附件类型",
        )
    return normalized
