"""资料预览：按文件格式返回文本、表格或 PDF 预览描述。"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core import library_policy
from app.core.config import settings
from app.models import LibraryDocument
from app.schemas.library.preview import LibraryPreviewOut
from app.services.library import extract as library_extract
from app.services.library import storage as library_storage
from app.services.library.version import get_version


def preview_document(
    db: Session,
    document: LibraryDocument,
    version_id: int | None = None,
) -> LibraryPreviewOut:
    """生成资料预览。"""
    version = get_version(db, version_id, None) if version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料还没有可预览版本")
    ocr_used = any(chunk.ocr_used for chunk in version.chunks)
    base = settings.api_prefix
    download_url = f"{base}/library/versions/{version.id}/download"
    preview_file_url = f"{base}/library/versions/{version.id}/preview-file"
    raw = library_storage.read_bytes(version.storage_key)
    suffix = version.extension.lower()
    if suffix in {".txt", ".md", ".markdown"}:
        text = _decode_text(raw)
        markdown = suffix in {".md", ".markdown"}
        truncated = not markdown and len(text) > library_policy.PREVIEW_TEXT_LIMIT
        return LibraryPreviewOut(
            kind="markdown" if markdown else "text",
            filename=version.original_filename,
            content_type=version.content_type,
            # Markdown 的 data URI 可能比纯文本上限更长，保留受上传大小限制的完整原文。
            text=text[: library_policy.PREVIEW_TEXT_LIMIT] if truncated else text,
            download_url=download_url,
            locator_support=["line", "section"],
            ocr_used=ocr_used,
            warning="内容过长，仅展示开头部分，请下载原文件查看完整内容" if truncated else None,
        )
    if suffix in {".xlsx", ".xls"}:
        sheets = library_extract.sheet_preview(version)
        if not sheets:
            text = "\n\n".join(chunk.content for chunk in version.chunks)
            if text:
                return LibraryPreviewOut(
                    kind="text",
                    filename=version.original_filename,
                    content_type="text/plain",
                    text=text[: library_policy.PREVIEW_TEXT_LIMIT],
                    download_url=download_url,
                    locator_support=["sheet", "row"],
                    ocr_used=ocr_used,
                    warning="表格网格暂不可用，当前展示已提取的内容；重新处理版本可恢复网格预览",
                )
        return LibraryPreviewOut(
            kind="sheet",
            filename=version.original_filename,
            content_type=version.content_type,
            sheets=sheets,
            download_url=download_url,
            locator_support=["sheet", "row", "cell"],
            ocr_used=ocr_used,
        )
    if suffix == ".pdf":
        return LibraryPreviewOut(
            kind="pdf",
            filename=version.original_filename,
            content_type="application/pdf",
            file_url=preview_file_url,
            download_url=download_url,
            locator_support=["page"],
            ocr_used=ocr_used,
        )
    if version.preview_key or version.searchable_pdf_key:
        return LibraryPreviewOut(
            kind="pdf",
            filename=version.original_filename,
            content_type="application/pdf",
            file_url=preview_file_url,
            download_url=download_url,
            locator_support=["page", "section"],
            ocr_used=ocr_used,
        )
    text = "\n\n".join(chunk.content for chunk in version.chunks)
    if text:
        return LibraryPreviewOut(
            kind="text",
            filename=version.original_filename,
            content_type="text/plain",
            text=text[: library_policy.PREVIEW_TEXT_LIMIT],
            download_url=download_url,
            locator_support=["section"],
            ocr_used=ocr_used,
            warning="版面预览服务暂不可用，当前展示提取文本",
        )
    return LibraryPreviewOut(
        kind="unavailable",
        filename=version.original_filename,
        content_type=version.content_type,
        download_url=download_url,
        warning="预览产物尚未生成，请稍后重试或下载原文件",
    )


def _decode_text(source: bytes) -> str:
    """解码资料预览文本。"""
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return source.decode(encoding)
        except UnicodeDecodeError:
            continue
    return source.decode("utf-8", errors="replace")
