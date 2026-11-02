"""资料库文件落盘与路径收敛。"""

import shutil
import uuid
from pathlib import Path

from fastapi import HTTPException, status

from app.core.config import settings
from app.models import LibraryDocument, LibraryDocumentVersion, LibraryUploadDraft


def library_root() -> Path:
    root = Path(settings.storage_dir) / "library"
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_incoming(batch_id: str, filename: str, content: bytes) -> str:
    safe_name = Path(filename or "").name or "document"
    suffix = Path(safe_name).suffix.lower()
    relative = Path("_incoming") / batch_id / f"{uuid.uuid4().hex}{suffix}"
    target = library_root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative.as_posix()


def path_of(storage_key: str) -> Path:
    root = library_root().resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents and target != root:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="非法的资料文件路径")
    return target


def read_bytes(storage_key: str) -> bytes:
    path = path_of(storage_key)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料文件已丢失")
    return path.read_bytes()


def move_to_version(
    draft: LibraryUploadDraft,
    document: LibraryDocument,
    version_no: int,
) -> str:
    """把暂存文件转成正式版本文件；数据库事务失败时由调用方保留暂存副本。"""
    suffix = Path(draft.filename).suffix.lower()
    relative = Path(str(document.id)) / f"v{version_no}" / f"original{suffix}"
    target = library_root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    source = path_of(draft.storage_key)
    if source.exists():
        shutil.move(str(source), target)
    return relative.as_posix()


def write_version_file(document_id: int, version_no: int, filename: str, content: bytes) -> str:
    relative = Path(str(document_id)) / f"v{version_no}" / filename
    target = library_root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return relative.as_posix()


def write_sibling_file(storage_key: str, filename: str, content: bytes) -> str:
    source = path_of(storage_key)
    target = source.parent / filename
    target.write_bytes(content)
    return target.relative_to(library_root()).as_posix()


def sibling_key_if_exists(storage_key: str, filename: str) -> str | None:
    """返回已有同目录产物，供 Worker 缓存和后续 API 读取共用。"""
    target = path_of(storage_key).with_name(filename)
    if not target.exists():
        return None
    return target.relative_to(library_root()).as_posix()


def move_to_version_key(
    storage_key: str | None,
    document_id: int,
    version_no: int,
    filename: str | None = None,
) -> str | None:
    if not storage_key:
        return None
    source = path_of(storage_key)
    target_name = filename or source.name
    relative = Path(str(document_id)) / f"v{version_no}" / target_name
    target = library_root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.exists():
        shutil.move(str(source), target)
    return relative.as_posix()


def delete_key(storage_key: str | None) -> None:
    if not storage_key:
        return
    try:
        path_of(storage_key).unlink(missing_ok=True)
    except HTTPException:
        return


def delete_document_files(document_id: int) -> None:
    directory = library_root() / str(document_id)
    try:
        shutil.rmtree(directory)
    except FileNotFoundError:
        return


def delete_version_files(version: LibraryDocumentVersion) -> None:
    for key in (version.storage_key, version.preview_key, version.searchable_pdf_key):
        delete_key(key)


def preview_file_path(version: LibraryDocumentVersion) -> Path | None:
    key = version.searchable_pdf_key or version.preview_key
    if not key:
        return None
    path = path_of(key)
    return path if path.exists() else None
