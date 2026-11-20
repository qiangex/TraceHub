"""资料导入图片的临时存储。

解析接口和确认接口是两次请求，图片二进制不适合在前端往返；这里按一次性
import_id 暂存，确认入库时再转成记录附件。批次超过保留期会自动清理。
"""

import hashlib
import json
import logging
import mimetypes
import re
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from fastapi import HTTPException, status

from app.core.config import settings
from app.core.storage import IMPORTS_ROOT, get_storage, import_batch_prefix, new_import_id
from app.schemas.library.import_parse import LibraryImportImage as ParsedImage

logger = logging.getLogger(__name__)

IMPORT_RETENTION_SECONDS = 24 * 60 * 60
MAX_IMPORT_IMAGES = 100
MANIFEST_NAME = "manifest.json"

_IMAGE_TYPES = {
    b"\x89PNG\r\n\x1a\n": (".png", "image/png"),
    b"\xff\xd8\xff": (".jpg", "image/jpeg"),
    b"GIF87a": (".gif", "image/gif"),
    b"GIF89a": (".gif", "image/gif"),
    b"BM": (".bmp", "image/bmp"),
}
_SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".emf", ".wmf"}
IMAGE_TOKEN_RE = re.compile(r"\[\[TRACEHUB_IMAGE_(\d+)\]\]")


@dataclass(frozen=True)
class ExtractedImage:
    """解析器从文档中直接读出的图片。"""

    filename: str
    content: bytes
    content_type: str | None = None


def image_token(index: int) -> str:
    """给文档里的图片分配稳定占位，让模型切分条目时保留图片归属。"""
    return f"[[TRACEHUB_IMAGE_{index}]]"


class DocumentImportBatch:
    """一次文档解析产生的图片批次。"""

    def __init__(self) -> None:
        """初始化 DocumentImportBatch。"""
        self.id = new_import_id()
        self.prefix = import_batch_prefix(self.id)
        self.storage = get_storage()
        self.images: dict[str, ParsedImage] = {}
        self._hashes: dict[str, str] = {}
        self._total_size = 0

    @property
    def has_images(self) -> bool:
        """判断导入内容是否包含图片。"""
        return bool(self.images)

    def add(self, image: ExtractedImage) -> ParsedImage | None:
        """保存一张图片；重复内容复用同一个暂存文件。"""
        if not image.content or len(self.images) >= MAX_IMPORT_IMAGES:
            return None
        digest = hashlib.sha256(image.content).hexdigest()
        if key := self._hashes.get(digest):
            return self.images.get(key)

        max_bytes = max(settings.max_upload_mb, 0) * 1024 * 1024
        if self._total_size + len(image.content) > max_bytes:
            return None

        suffix, content_type = _image_identity(image)
        filename = _safe_filename(image.filename, suffix)
        key = f"{hashlib.sha256(image.content + self.id.encode()).hexdigest()[:32]}{suffix}"
        self.storage.write_bytes(self.object_key(key), image.content)

        parsed = ParsedImage(
            key=key,
            filename=filename,
            content_type=image.content_type or content_type,
            size=len(image.content),
        )
        self.images[key] = parsed
        self._hashes[digest] = key
        self._total_size += len(image.content)
        return parsed

    def add_many(self, images: list[ExtractedImage]) -> list[ParsedImage]:
        """批量加入待处理文件。"""
        stored: list[ParsedImage] = []
        seen: set[str] = set()
        for image in images:
            parsed = self.add(image)
            if parsed and parsed.key not in seen:
                stored.append(parsed)
                seen.add(parsed.key)
        return stored

    def finalize(self, owner_id: int) -> None:
        """写入归属信息，确认接口只能由同一用户消费。"""
        manifest = {
            "owner_id": owner_id,
            "created_at": time.time(),
            "images": {key: image.model_dump() for key, image in self.images.items()},
        }
        self.storage.write_bytes(
            self.object_key(MANIFEST_NAME),
            json.dumps(manifest, ensure_ascii=False, indent=2).encode(),
        )

    def discard(self) -> None:
        """清理批次中的暂存文件。"""
        _delete_prefix(self.storage, self.prefix)

    def object_key(self, filename: str) -> str:
        """生成批次内文件对象键。"""
        return f"{self.prefix}/{filename}"


@dataclass(frozen=True)
class LoadedImport:
    """已加载的导入批次。"""
    prefix: str
    images: dict[str, ParsedImage]


def create_batch() -> DocumentImportBatch:
    """创建导入批次并写入暂存文件。"""
    purge_expired()
    return DocumentImportBatch()


def load_batch(import_id: str, owner_id: int) -> LoadedImport:
    """读取并校验待消费的导入批次。"""
    storage = get_storage()
    prefix = import_batch_prefix(_safe_import_id(import_id))
    manifest_key = f"{prefix}/{MANIFEST_NAME}"
    if not storage.exists(manifest_key):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="导入图片已过期，请重新解析文档")

    try:
        manifest = json.loads(storage.read_bytes(manifest_key))
        owner = int(manifest["owner_id"])
        images = {
            _safe_image_key(key): ParsedImage.model_validate(value)
            for key, value in manifest["images"].items()
        }
    except (KeyError, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        _delete_prefix(storage, prefix)
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="导入图片已失效，请重新解析文档") from None

    if owner != owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权使用这次导入的图片")
    if not all(storage.exists(f"{prefix}/{key}") for key in images):
        _delete_prefix(storage, prefix)
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="导入图片文件已丢失，请重新解析文档")
    return LoadedImport(prefix=prefix, images=images)


def discard_batch(prefix: str) -> None:
    """清理导入批次及其暂存文件。"""
    _delete_prefix(get_storage(), prefix)


def purge_expired() -> None:
    """清理用户中途放弃、未确认入库的临时图片。"""
    cutoff = time.time() - IMPORT_RETENTION_SECONDS
    expired: dict[str, float] = {}
    for item in get_storage().iter_objects(IMPORTS_ROOT):
        import_id = _import_id_from_key(item.key)
        if import_id is None:
            continue
        prefix = import_batch_prefix(import_id)
        expired[prefix] = max(expired.get(prefix, 0.0), item.modified_at.timestamp())
    for prefix, modified in expired.items():
        if modified < cutoff:
            _delete_prefix(get_storage(), prefix)


def _import_id_from_key(key: str) -> str | None:
    """从对象键中取出合法批次 ID；目录结构变化时不会误删无关文件。"""
    prefix = f"{IMPORTS_ROOT}/"
    if not key.startswith(prefix):
        return None
    remainder = key[len(prefix) :]
    batch_id, separator, _ = remainder.partition("/")
    if not separator:
        return None
    try:
        import_batch_prefix(batch_id)
    except ValueError:
        return None
    return batch_id


def _safe_import_id(import_id: str) -> str:
    """校验并返回安全的导入批次标识。"""
    try:
        import_batch_prefix(import_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="导入批次标识无效") from None
    return import_id


def _safe_image_key(key: str) -> str:
    """校验图片对象键不会越出导入目录。"""
    path = PurePosixPath(key)
    if path.name != key or not key or key in {".", ".."}:
        raise ValueError("非法的图片键")
    return key


def _delete_prefix(storage, prefix: str) -> None:
    """删除导入批次的临时对象。"""
    try:
        storage.delete_prefix(prefix)
    except Exception:
        logger.warning("清理导入临时文件失败: %s", prefix, exc_info=True)


def _safe_filename(filename: str, suffix: str) -> str:
    """从用户文件名中取安全的基础名。"""
    name = PurePosixPath((filename or "").replace("\\", "/")).name.strip()
    if not name:
        return f"image{suffix}"
    path = Path(name)
    return name if path.suffix else f"{name}{suffix}"


def _image_identity(image: ExtractedImage) -> tuple[str, str | None]:
    """优先按文件签名识别，避免把文档里的普通二进制误当图片。"""
    for signature, identity in _IMAGE_TYPES.items():
        if image.content.startswith(signature):
            return identity

    suffix = Path(image.filename).suffix.lower()
    content_type = image.content_type
    if not content_type:
        content_type = mimetypes.guess_type(image.filename)[0]
    if content_type == "image/svg+xml" or image.content.lstrip().startswith(b"<svg"):
        return ".svg", "image/svg+xml"
    if content_type == "image/webp" or image.content[:4] == b"RIFF":
        return ".webp", "image/webp"
    if suffix in _SUPPORTED_IMAGE_SUFFIXES:
        return suffix, content_type
    return ".bin", content_type
