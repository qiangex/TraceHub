"""资料库对象键与文件操作。"""

import logging
from pathlib import Path, PurePosixPath
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.storage import (
    STAGING_ROOT,
    FilePayload,
    content_disposition,
    document_derived_key,
    document_original_key,
    document_prefix,
    get_storage,
    staging_original_key,
)
from app.core.storage import derived_key as build_derived_key
from app.models import LibraryDocument, LibraryDraft, LibraryVersion

logger = logging.getLogger(__name__)


def save_incoming(batch_id: str, filename: str, content: bytes) -> str:
    """把上传文件放进暂存区；正式路径要等资料和版本号确定后再生成。"""
    suffix = Path(filename or "").suffix.lower()
    storage_key = staging_original_key(batch_id, suffix)
    get_storage().write_bytes(storage_key, content)
    return storage_key


def read_bytes(storage_key: str) -> bytes:
    """读取一个字节对象。"""
    try:
        return get_storage().read_bytes(storage_key)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料文件已丢失") from None


def derived_key(storage_key: str, filename: str) -> str:
    """生成资料派生文件对象键。"""
    return build_derived_key(storage_key, filename)


def new_derived_batch(storage_key: str) -> str:
    """为重处理产物生成独立目录，已发布的对象键保持不变。"""
    return derived_key(storage_key, uuid4().hex)


def write_derived_files(
    storage_key: str, files: dict[str, bytes], *, batch_prefix: str | None = None
) -> dict[str, str]:
    """写入派生文件，返回供发布使用的对象键。"""
    keys = {}
    for filename, content in files.items():
        key = derived_key(storage_key, filename)
        if batch_prefix is not None:
            key = f"{batch_prefix}/{PurePosixPath(key).name}"
        get_storage().write_bytes(key, content)
        keys[filename] = key
    return keys



def discard_derived_batch(prefix: str) -> None:
    """删除确定从未提交的重处理产物。"""
    try:
        get_storage().delete_prefix(prefix)
    except Exception:
        logger.warning("清理未发布的派生文件失败: %s", prefix, exc_info=True)


def derived_key_if_exists(storage_key: str, filename: str) -> str | None:
    """返回实际存在的派生文件对象键。"""
    key = derived_key(storage_key, filename)
    return key if get_storage().exists(key) else None


def copy_to_version(
    draft: LibraryDraft,
    document: LibraryDocument,
    version_no: int,
) -> str:
    """把暂存原件复制到正式版本路径；数据库提交成功后再清理暂存。"""
    target_key = document_original_key(document.id, version_no, draft.extension)
    _copy_once(draft.storage_key, target_key)
    return target_key


def copy_derived_to_version(
    source_key: str | None,
    document_id: int,
    version_no: int,
    filename: str,
) -> str | None:
    """把派生文件复制到目标版本。"""
    if not source_key:
        return None
    target_key = document_derived_key(document_id, version_no, filename)
    if get_storage().exists(source_key):
        _copy_once(source_key, target_key)
        return target_key
    return target_key if get_storage().exists(target_key) else None


def copy_version_to_document(
    version: LibraryVersion,
    document_id: int,
    version_no: int,
) -> None:
    """归并资料时把版本文件复制到新资料目录，避免数据库和对象键脱节。"""
    target_original = document_original_key(document_id, version_no, version.extension)
    _copy_once(version.storage_key, target_original)
    target_preview = copy_derived_to_version(version.preview_key, document_id, version_no, "preview.pdf")
    target_searchable = copy_derived_to_version(
        version.searchable_pdf_key,
        document_id,
        version_no,
        "searchable.pdf",
    )
    target_sheet = copy_derived_to_version(version.sheet_preview_key, document_id, version_no, "preview.xlsx")

    version.storage_key = target_original
    version.preview_key = target_preview
    version.searchable_pdf_key = target_searchable
    version.sheet_preview_key = target_sheet


def discard_staging(storage_key: str | None) -> None:
    """删除一次上传的整个暂存目录，包括派生预览。"""
    if not storage_key:
        return
    key = PurePosixPath(storage_key)
    if not key.as_posix().startswith(f"{STAGING_ROOT}/"):
        return
    try:
        get_storage().delete_prefix(key.parent.as_posix())
    except Exception:
        logger.warning("清理上传暂存失败: %s", storage_key, exc_info=True)


def delete_document_files(document_id: int) -> None:
    """删除资料及其版本关联的全部文件。"""
    try:
        get_storage().delete_prefix(document_prefix(document_id))
    except Exception:
        logger.warning("清理资料文件失败: document_id=%s", document_id, exc_info=True)


def delete_unused_version(db: Session, document_id: int, storage_key: str) -> None:
    """拆分提交后清理无人引用的旧版本目录，避免下次上传复用旧文件。"""
    prefix = PurePosixPath(storage_key).parent.as_posix()
    # 和新版本落盘共用资料行锁，防止检查引用后并发上传刚好复用此目录。
    db.execute(
        select(LibraryDocument.id).where(LibraryDocument.id == document_id).with_for_update()
    ).scalar_one_or_none()
    # 历史拆分可能让其他版本仍引用旧目录，不能只按原资料编号删除。
    referenced = db.execute(
        select(LibraryVersion.id).where(
            or_(
                LibraryVersion.storage_key.startswith(f"{prefix}/"),
                LibraryVersion.preview_key.startswith(f"{prefix}/"),
                LibraryVersion.searchable_pdf_key.startswith(f"{prefix}/"),
                LibraryVersion.sheet_preview_key.startswith(f"{prefix}/"),
            )
        ).limit(1)
    ).scalar_one_or_none()
    if referenced is not None:
        return
    try:
        get_storage().delete_prefix(prefix)
    except Exception:
        logger.warning("清理旧版本目录失败: %s", prefix, exc_info=True)


def preview_file_key(version: LibraryVersion) -> str | None:
    """返回资料预览文件对象键。"""
    key = version.searchable_pdf_key or version.preview_key
    if key and get_storage().exists(key):
        return key
    return None


def build_preview_file(version: LibraryVersion) -> FilePayload:
    """构造资料预览文件内容与响应头。"""
    storage = get_storage()
    storage_key = preview_file_key(version)
    if storage_key is None and version.extension == ".pdf":
        storage_key = version.storage_key if storage.exists(version.storage_key) else None
    if storage_key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="预览文件尚未生成")
    filename = f"{Path(version.original_filename).stem}.pdf"
    return FilePayload(
        chunks=storage.iter_bytes(storage_key),
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(filename, inline=True)},
    )


def build_original_file(version: LibraryVersion) -> FilePayload:
    """构造资料原文件下载内容与响应头。"""
    storage = get_storage()
    if not storage.exists(version.storage_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料文件已丢失")
    return FilePayload(
        chunks=storage.iter_bytes(version.storage_key),
        media_type=version.content_type or "application/octet-stream",
        headers={"Content-Disposition": content_disposition(version.original_filename)},
    )


def _copy_once(source_key: str, target_key: str) -> None:
    """有源文件时覆盖旧副本，源已清理时允许复用重试留下的目标。"""
    storage = get_storage()
    # 拆分后的版本号可能复用；旧目录清理失败不能让新版本读到旧字节。
    if storage.exists(target_key):
        if storage.exists(source_key):
            storage.write_chunks(target_key, storage.iter_bytes(source_key))
        return
    storage.copy(source_key, target_key)
