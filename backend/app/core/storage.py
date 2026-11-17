"""文件存储抽象与对象键约定。

业务层只保存相对对象键，不感知本地磁盘、S3 或 MinIO 的差异；切换后端时
不需要改附件、资料库和导入链路。
"""

import hashlib
import os
import re
import shutil
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Protocol
from urllib.parse import quote

from app.core.config import settings

SHARD_COUNT = 256
ATTACHMENTS_ROOT = "ledger/attachments"
OPS_ATTACHMENTS_ROOT = "ops/attachments"
DOCUMENTS_ROOT = "library/documents"
STAGING_ROOT = "library/staging"
IMPORTS_ROOT = "tmp/document-imports"


@dataclass(frozen=True)
class StoredObject:
    """对象存储中的一项文件元数据。"""

    key: str
    size: int
    modified_at: datetime


@dataclass(frozen=True)
class FilePayload:
    """待返回的文件内容及其响应元数据。"""

    chunks: Iterable[bytes]
    media_type: str
    headers: dict[str, str]


class Storage(Protocol):
    """业务层依赖的最小对象存储接口。"""

    def write_bytes(self, key: str, content: bytes) -> None:
        """写入一个字节对象。"""
        ...

    def write_chunks(self, key: str, chunks: Iterable[bytes]) -> int:
        """按块写入文件流。"""
        ...

    def read_bytes(self, key: str) -> bytes:
        """读取一个字节对象。"""
        ...

    def exists(self, key: str) -> bool:
        """判断对象是否存在。"""
        ...

    def delete(self, key: str) -> None:
        """删除单个对象。"""
        ...

    def delete_prefix(self, prefix: str) -> None:
        """删除指定前缀下的全部对象。"""
        ...

    def move(self, source_key: str, target_key: str) -> None:
        """移动对象。"""
        ...

    def copy(self, source_key: str, target_key: str) -> None:
        """复制对象。"""
        ...

    def iter_bytes(self, key: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        """按块读取对象内容。"""
        ...

    def iter_objects(self, prefix: str) -> Iterator[StoredObject]:
        """遍历指定前缀下的对象。"""
        ...


class LocalStorage:
    """开发环境使用的本地文件后端。"""

    def __init__(self, root: Path):
        """初始化 LocalStorage。"""
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def write_bytes(self, key: str, content: bytes) -> None:
        """写入一个字节对象。"""
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_bytes(content)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

    def write_chunks(self, key: str, chunks: Iterable[bytes]) -> int:
        """按块写入文件流。"""
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        total = 0
        try:
            with temporary.open("wb") as file:
                for chunk in chunks:
                    if not chunk:
                        continue
                    file.write(chunk)
                    total += len(chunk)
            os.replace(temporary, target)
            return total
        finally:
            temporary.unlink(missing_ok=True)

    def read_bytes(self, key: str) -> bytes:
        """读取一个字节对象。"""
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        """判断对象是否存在。"""
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        """删除单个对象。"""
        self._path(key).unlink(missing_ok=True)

    def delete_prefix(self, prefix: str) -> None:
        """删除指定前缀下的全部对象。"""
        target = self._path(prefix)
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)

    def move(self, source_key: str, target_key: str) -> None:
        """移动对象。"""
        source, target = self._move_pair(source_key, target_key)
        shutil.move(str(source), target)

    def copy(self, source_key: str, target_key: str) -> None:
        """复制对象。"""
        source, target = self._move_pair(source_key, target_key)
        shutil.copy2(source, target)

    def iter_bytes(self, key: str, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        """按块读取对象内容。"""
        with self._path(key).open("rb") as file:
            while chunk := file.read(chunk_size):
                yield chunk

    def iter_objects(self, prefix: str) -> Iterator[StoredObject]:
        """遍历指定前缀下的对象。"""
        target = self.root if not prefix else self._path(prefix)
        if not target.is_dir():
            return
        for path in target.rglob("*"):
            if not path.is_file():
                continue
            stat = path.stat()
            yield StoredObject(
                key=path.relative_to(self.root).as_posix(),
                size=stat.st_size,
                modified_at=datetime.fromtimestamp(stat.st_mtime, UTC),
            )

    def _path(self, key: str) -> Path:
        """把相对对象键安全解析到存储根目录。"""
        relative = checked_key(key)
        target = (self.root / relative).resolve()
        if target != self.root and self.root not in target.parents:
            raise ValueError("非法的存储键")
        return target

    def _move_pair(self, source_key: str, target_key: str) -> tuple[Path, Path]:
        """解析移动或复制的源目标路径并创建目标目录。"""
        source = self._path(source_key)
        target = self._path(target_key)
        if target.exists():
            raise FileExistsError(f"目标文件已存在: {target_key}")
        if not source.exists():
            raise FileNotFoundError(f"源文件不存在: {source_key}")
        target.parent.mkdir(parents=True, exist_ok=True)
        return source, target


def get_storage() -> Storage:
    """按配置返回存储后端；目前发布版只启用本地文件。"""
    if settings.storage_backend != "local":
        raise RuntimeError(f"不支持的 STORAGE_BACKEND: {settings.storage_backend}")
    return LocalStorage(Path(settings.storage_dir))


def checked_key(key: str) -> PurePosixPath:
    """拒绝绝对路径、反斜杠和目录穿越，所有数据库对象键都要先经过这里。"""
    if not key or key.startswith("/") or "\\" in key:
        raise ValueError("非法的存储键")
    path = PurePosixPath(key)
    if any(part in {"", ".", ".."} for part in path.parts):
        raise ValueError("非法的存储键")
    return path


def content_disposition(filename: str, *, inline: bool = False) -> str:
    """生成兼容中文文件名的 Content-Disposition。"""
    safe_name = re.sub(r"[^A-Za-z0-9._ -]", "_", filename).strip(" .") or "download"
    disposition = "inline" if inline else "attachment"
    return f"{disposition}; filename=\"{safe_name}\"; filename*=UTF-8''{quote(filename, safe='')}"


def shard_for(identifier: int) -> str:
    """用稳定 ID 做两级散列，避免单个目录随生产数据增长无限膨胀。"""
    return f"{identifier % SHARD_COUNT:02x}"


def attachment_key(item_id: int, suffix: str) -> str:
    """生成附件对象键。"""
    suffix = normalized_suffix(suffix)
    return f"{ATTACHMENTS_ROOT}/{shard_for(item_id)}/{item_id}/{uuid.uuid4().hex}{suffix}"


def attachment_prefix(item_id: int) -> str:
    """返回附件对象键前缀。"""
    return f"{ATTACHMENTS_ROOT}/{shard_for(item_id)}/{item_id}"


def ops_attachment_key(unit_id: int, suffix: str) -> str:
    """生成运维档案附件对象键。"""
    suffix = normalized_suffix(suffix)
    return f"{OPS_ATTACHMENTS_ROOT}/{shard_for(unit_id)}/{unit_id}/{uuid.uuid4().hex}{suffix}"


def ops_attachment_prefix(unit_id: int) -> str:
    """返回运维档案附件对象键前缀。"""
    return f"{OPS_ATTACHMENTS_ROOT}/{shard_for(unit_id)}/{unit_id}"


def document_prefix(document_id: int) -> str:
    """返回资料对象键前缀。"""
    return f"{DOCUMENTS_ROOT}/{shard_for(document_id)}/{document_id}"


def document_version_prefix(document_id: int, version_no: int) -> str:
    """返回资料版本对象键前缀。"""
    return f"{document_prefix(document_id)}/v{version_no}"


def document_original_key(document_id: int, version_no: int, suffix: str) -> str:
    """生成资料原文件对象键。"""
    return f"{document_version_prefix(document_id, version_no)}/original{normalized_suffix(suffix)}"


def document_derived_key(document_id: int, version_no: int, filename: str) -> str:
    """生成资料派生文件对象键。"""
    return f"{document_version_prefix(document_id, version_no)}/derived/{filename}"


def staging_upload_prefix(
    batch_id: str,
    *,
    upload_token: str | None = None,
    created_at: datetime | None = None,
) -> str:
    """返回上传暂存区前缀。"""
    stamp = created_at or datetime.now(UTC)
    token = upload_token or uuid.uuid4().hex
    return f"{STAGING_ROOT}/{stamp:%Y/%m}/{batch_token(batch_id)}/{token}"


def staging_original_key(
    batch_id: str,
    suffix: str,
    *,
    upload_token: str | None = None,
    created_at: datetime | None = None,
) -> str:
    """生成暂存原文件对象键。"""
    prefix = staging_upload_prefix(batch_id, upload_token=upload_token, created_at=created_at)
    return f"{prefix}/original{normalized_suffix(suffix)}"


def derived_key(original_key: str, filename: str) -> str:
    """派生文件与原文件分开存，删除/重建预览时不会碰原件。"""
    parent = checked_key(original_key).parent
    name = PurePosixPath(filename)
    if name.name != filename or not filename:
        raise ValueError("非法的派生文件名")
    return f"{parent}/derived/{filename}"


def import_batch_prefix(import_id: str) -> str:
    """导入批次 ID 自带时间戳，读取时无需扫描整棵临时目录。"""
    if not re.fullmatch(r"\d{14}[0-9a-f]{32}", import_id):
        raise ValueError("导入批次标识无效")
    return f"{IMPORTS_ROOT}/{import_id[:4]}/{import_id[4:6]}/{import_id}"


def new_import_id(now: datetime | None = None) -> str:
    """生成上传批次标识。"""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%d%H%M%S")
    return f"{stamp}{uuid.uuid4().hex}"


def batch_token(batch_id: str) -> str:
    """用户传来的批次号只落库，路径使用固定长度摘要。"""
    return hashlib.sha256(batch_id.encode("utf-8")).hexdigest()[:20]


def normalized_suffix(suffix: str) -> str:
    """规范化文件扩展名。"""
    if not suffix:
        return ""
    value = suffix.lower()
    if not value.startswith("."):
        value = f".{value}"
    if "/" in value or "\\" in value or value in {".", ".."}:
        raise ValueError("非法的文件扩展名")
    return value
