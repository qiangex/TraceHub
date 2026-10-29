"""文档导入图片的临时存储。

解析接口和确认接口是两次请求，图片二进制不适合在前端往返；这里按一次性
import_id 暂存，确认入库时再转成记录附件。批次超过保留期会自动清理。
"""

import hashlib
import json
import mimetypes
import re
import shutil
import time
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.document import ParsedImage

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
        self.id = uuid.uuid4().hex
        self.root = _imports_root() / self.id
        self.root.mkdir(parents=True, exist_ok=False)
        self.images: dict[str, ParsedImage] = {}
        self._hashes: dict[str, str] = {}
        self._total_size = 0

    @property
    def has_images(self) -> bool:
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
        key = f"{uuid.uuid4().hex}{suffix}"
        (self.root / key).write_bytes(image.content)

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
        (self.root / MANIFEST_NAME).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def discard(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


@dataclass(frozen=True)
class LoadedImport:
    root: Path
    images: dict[str, ParsedImage]


def create_batch() -> DocumentImportBatch:
    purge_expired()
    return DocumentImportBatch()


def load_batch(import_id: str, owner_id: int) -> LoadedImport:
    """读取并校验待消费的导入批次。"""
    root = _imports_root() / _safe_import_id(import_id)
    manifest_path = root / MANIFEST_NAME
    if not manifest_path.is_file():
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="导入图片已过期，请重新解析文档")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        owner = int(manifest["owner_id"])
        images = {
            key: ParsedImage.model_validate(value)
            for key, value in manifest["images"].items()
        }
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        shutil.rmtree(root, ignore_errors=True)
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="导入图片已失效，请重新解析文档") from None

    if owner != owner_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权使用这次导入的图片")
    if not all((root / key).is_file() for key in images):
        shutil.rmtree(root, ignore_errors=True)
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="导入图片文件已丢失，请重新解析文档")
    return LoadedImport(root=root, images=images)


def discard_batch(root: Path) -> None:
    shutil.rmtree(root, ignore_errors=True)


def purge_expired() -> None:
    """清理用户中途放弃、未确认入库的临时图片。"""
    root = _imports_root()
    cutoff = time.time() - IMPORT_RETENTION_SECONDS
    for child in root.iterdir() if root.exists() else []:
        if not child.is_dir():
            continue
        try:
            modified = child.stat().st_mtime
        except OSError:
            continue
        if modified < cutoff:
            shutil.rmtree(child, ignore_errors=True)


def _imports_root() -> Path:
    root = Path(settings.storage_dir) / "_document_imports"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_import_id(import_id: str) -> str:
    if len(import_id) != 32 or any(char not in "0123456789abcdef" for char in import_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="导入批次标识无效")
    return import_id


def _safe_filename(filename: str, suffix: str) -> str:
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
