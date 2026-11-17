"""运维档案附件业务。"""

import hashlib
import logging
import mimetypes
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import DataScope, apply_ops_scope
from app.core.storage import FilePayload, Storage, content_disposition, get_storage, ops_attachment_key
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

# 预览白名单之外，只额外放开压缩包和文本类高风险格式（仅允许下载）。
OPS_UPLOAD_TYPES = OPS_PREVIEW_TYPES | frozenset(
    {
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


@dataclass(frozen=True)
class OpsAttachmentUpload:
    """一次待保存的附件上传。"""

    filename: str
    content_type: str | None
    stream: BinaryIO


def create_attachments_from_upload(
    db: Session,
    unit: OpsUnit,
    actor: User,
    *,
    uploads: Iterable[OpsAttachmentUpload],
) -> list[OpsAttachment]:
    """批量保存附件；任一文件失败时回滚全部记录并清理已写入文件。"""
    ensure_unit_editable(unit)
    upload_list = list(uploads)
    if not upload_list:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="请选择要上传的文件")

    storage = get_storage()
    attachments: list[OpsAttachment] = []
    storage_keys: list[str] = []
    try:
        for upload in upload_list:
            safe_name = Path(upload.filename or "").name or "attachment"
            normalized_type = normalize_upload_content_type(safe_name, upload.content_type)
            storage_key = ops_attachment_key(unit.id, Path(safe_name).suffix)
            size, sha256 = _write_upload(storage, storage_key, upload.stream)
            storage_keys.append(storage_key)
            attachment = OpsAttachment(
                unit=unit,
                uploader_id=actor.id,
                filename=safe_name,
                storage_key=storage_key,
                content_type=normalized_type,
                size=size,
                sha256=sha256,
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
            attachments.append(attachment)
        db.commit()
    except Exception:
        db.rollback()
        _delete_uploaded_files(storage, storage_keys)
        raise
    for attachment in attachments:
        db.refresh(attachment)
    return attachments


def _write_upload(storage: Storage, storage_key: str, stream: BinaryIO) -> tuple[int, str]:
    """分块写入单个文件，同时限制大小并计算 SHA-256。"""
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
    return size, digest.hexdigest()


def _delete_uploaded_files(storage: Storage, storage_keys: Iterable[str]) -> None:
    """批量上传回滚时清理已写入的文件。"""
    for storage_key in storage_keys:
        try:
            storage.delete(storage_key)
        except Exception:
            logger.warning("清理未提交的运维档案附件失败: %s", storage_key, exc_info=True)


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


def build_preview_file(attachment: OpsAttachment) -> FilePayload:
    """构造可安全内嵌预览的附件内容与响应头。"""
    content_type = (attachment.content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in OPS_PREVIEW_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="该文件类型不支持在线预览，请下载查看",
        )
    storage = get_storage()
    if not storage.exists(attachment.storage_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return FilePayload(
        chunks=storage.iter_bytes(attachment.storage_key),
        media_type=content_type,
        headers={
            "Content-Disposition": content_disposition(attachment.filename, inline=True),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


def build_download_file(attachment: OpsAttachment) -> FilePayload:
    """构造附件下载内容与响应头。"""
    storage = get_storage()
    if not storage.exists(attachment.storage_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return FilePayload(
        chunks=storage.iter_bytes(attachment.storage_key),
        media_type=attachment.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": content_disposition(attachment.filename),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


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
