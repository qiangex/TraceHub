"""资料文本提取、Office 转换、PDF OCR 和检索分块。"""

import io
import logging
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from app.core import library_policy
from app.services.library import ocr as library_ocr
from app.services.library import storage as library_storage
from app.services.library.parsing.assets import ExtractedImage
from app.services.library.parsing.ooxml import docx_text_with_images, xlsx_images_by_row

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}

IMAGE_TOKEN_RE = re.compile(r"\[\[TRACEHUB_IMAGE_\d+]]")
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
SHEET_PREVIEW_FILENAME = "preview.xlsx"


@dataclass
class ExtractionResult:
    """资料文本抽取结果。"""
    text: str
    chunks: list[dict] = field(default_factory=list)
    preview_key: str | None = None
    searchable_pdf_key: str | None = None
    sheet_preview_key: str | None = None
    preview_status: str = "ready"
    ocr_status: str = "not_needed"
    warnings: list[str] = field(default_factory=list)


def extract(storage_key: str, extension: str, filename: str) -> ExtractionResult:
    """按格式提取可检索文本，并尽力生成统一预览产物。"""
    suffix = extension.lower()
    source = library_storage.read_bytes(storage_key)
    if suffix in TEXT_EXTENSIONS:
        return _text_document(storage_key, source)
    if suffix == ".docx":
        return _docx_document(storage_key, source)
    if suffix == ".doc":
        return _legacy_word_document(storage_key)
    if suffix == ".xlsx":
        return _sheet_document(storage_key, source, suffix)
    if suffix == ".xls":
        return _legacy_sheet_document(storage_key)
    if suffix == ".pdf":
        return _pdf_document(storage_key, source, filename)
    return ExtractionResult(
        text="",
        preview_status="unavailable",
        ocr_status="not_needed",
        warnings=[f"暂不支持 {suffix or '该'} 格式的在线预览"],
    )


def sheet_preview(storage_key: str, extension: str, *, max_rows: int | None = None) -> list[dict]:
    """读取工作表网格预览；大表只取前若干行，避免把接口拖死。"""
    data = sheet_source_bytes(storage_key, extension)
    if data is None:
        return []
    return _read_sheets(data, max_rows=max_rows or library_policy.SHEET_PREVIEW_ROWS)


def sheet_source_bytes(storage_key: str, extension: str) -> bytes | None:
    """优先读取 Worker 缓存的 XLSX，避免 API 进程为了旧版表格再依赖 LibreOffice。"""
    data = library_storage.read_bytes(storage_key)
    if extension.lower() != ".xls":
        return data
    converted, _preview_key = _legacy_sheet_workbook_bytes(storage_key, data)
    return converted


def _text_document(storage_key: str, source: bytes) -> ExtractionResult:
    """提取纯文本资料内容。"""
    text = _decode(source)
    return ExtractionResult(text=text, chunks=_chunk_plain_text(text), preview_status="ready")


def _docx_document(storage_key: str, source: bytes) -> ExtractionResult:
    """提取 Word 正文和图片。"""
    try:
        text, images = docx_text_with_images(source)
    except (ImportError, ValueError, KeyError):
        text = ""
        images = {}
    text = IMAGE_TOKEN_RE.sub("", text).strip()
    image_chunks, image_text, image_ocr_status, image_warnings = _ocr_embedded_images(images)
    chunks = _chunk_plain_text(text)
    chunks.extend(image_chunks)
    preview = _convert_storage_file(storage_key, "pdf")
    warnings = image_warnings
    preview_key = None
    preview_status = "unavailable"
    if preview:
        preview_key = library_storage.write_derived_file(storage_key, "preview.pdf", preview)
        preview_status = "ready"
    else:
        warnings.append("LibreOffice 不可用，暂时无法生成 Word 版面预览")
    return ExtractionResult(
        text="\n\n".join(part for part in (text, image_text) if part),
        chunks=chunks,
        preview_key=preview_key,
        preview_status=preview_status,
        ocr_status=image_ocr_status,
        warnings=warnings,
    )


def _legacy_word_document(storage_key: str) -> ExtractionResult:
    """转换并提取旧版 Word 内容。"""
    docx = _convert_storage_file(storage_key, "docx")
    preview = _convert_storage_file(storage_key, "pdf")
    warnings: list[str] = []
    text = ""
    image_chunks: list[dict] = []
    image_text = ""
    image_ocr_status = "not_needed"
    if docx:
        try:
            text, images = docx_text_with_images(docx)
            image_chunks, image_text, image_ocr_status, image_warnings = _ocr_embedded_images(images)
            warnings.extend(image_warnings)
        except (ImportError, ValueError, KeyError):
            warnings.append("DOC 已转换成功，但正文读取失败")
    else:
        warnings.append("LibreOffice 不可用，无法读取 .doc 正文")
    preview_key = None
    preview_status = "unavailable"
    if preview:
        preview_key = library_storage.write_derived_file(storage_key, "preview.pdf", preview)
        preview_status = "ready"
    else:
        warnings.append("LibreOffice 不可用，暂时无法生成 DOC 版面预览")
    return ExtractionResult(
        text="\n\n".join(part for part in (IMAGE_TOKEN_RE.sub("", text).strip(), image_text) if part),
        chunks=[*_chunk_plain_text(text), *image_chunks],
        preview_key=preview_key,
        preview_status=preview_status,
        ocr_status=image_ocr_status,
        warnings=warnings,
    )


def _sheet_document(storage_key: str, source: bytes, extension: str) -> ExtractionResult:
    """提取 Excel 工作表内容。"""
    sheets = _read_sheets(source)
    text_parts: list[str] = []
    chunks: list[dict] = []
    for sheet in sheets:
        sheet_name = str(sheet["name"])
        rows = sheet["rows"]
        text_parts.append(f"工作表：{sheet_name}")
        for start in range(0, len(rows), 40):
            block = rows[start : start + 40]
            lines = [
                f"第 {start + index + 1} 行：{' | '.join(cell for cell in row if cell)}"
                for index, row in enumerate(block)
            ]
            content = "\n".join(line for line in lines if line.split("：", 1)[-1])
            if not content:
                continue
            chunks.append(
                {
                    "content": content,
                    "locator": {
                        "sheet": sheet_name,
                        "row_from": start + 1,
                        "row_to": start + len(block),
                    },
                    "page": None,
                    "sheet_name": sheet_name,
                    "row_from": start + 1,
                    "row_to": start + len(block),
                    "ocr_used": False,
                }
            )
            text_parts.append(content)
    image_chunks, image_text, image_ocr_status, image_warnings = _sheet_image_chunks(
        source,
        sheets[0]["name"] if sheets else "工作表",
    )
    chunks.extend(image_chunks)
    if image_text:
        text_parts.append(image_text)
    return ExtractionResult(
        text="\n\n".join(text_parts),
        chunks=chunks,
        preview_status="ready",
        ocr_status=image_ocr_status,
        warnings=image_warnings,
    )


def _legacy_sheet_document(storage_key: str) -> ExtractionResult:
    """转换并提取旧版 Excel 内容。"""
    source = library_storage.read_bytes(storage_key)
    converted, preview_key = _legacy_sheet_workbook_bytes(storage_key, source)
    warnings: list[str] = []
    if converted is None:
        warnings.append("LibreOffice 不可用，无法读取 .xls 工作表")
        return ExtractionResult(
            text="",
            preview_status="unavailable",
            ocr_status="not_needed",
            warnings=warnings,
        )
    result = _sheet_document(storage_key, converted, ".xlsx")
    result.sheet_preview_key = preview_key
    result.warnings.extend(warnings)
    return result


def _pdf_document(storage_key: str, source: bytes, filename: str) -> ExtractionResult:
    """提取 PDF 文本并按页执行 OCR。"""
    warnings: list[str] = []
    if _load_pdf_reader() is None:
        warnings.append("服务端未安装 PDF 文本提取组件，暂时只能预览、不能全文检索")
        return ExtractionResult(
            text="",
            preview_status="ready",
            ocr_status="unavailable",
            warnings=warnings,
        )

    searchable = None
    pages, ocr_status = _extract_pdf_pages(source)
    ocr_pages: set[int] = set()
    if ocr_status == "needed":
        searchable = _run_ocr(storage_key, filename)
        if searchable is not None:
            ocr_pages = {index for index, page in enumerate(pages, start=1) if len(page.strip()) < 30}
            pages, _ = _extract_pdf_pages(searchable)
            ocr_status = "done"
        else:
            warnings.append("扫描页需要 OCR，但 OCR 服务未就绪；当前只能按文件信息检索")
            ocr_status = "failed"

    text = "\n\n".join(page for page in pages if page)
    chunks = _chunk_pdf_pages(pages, text, ocr_pages)
    searchable_key = (
        library_storage.write_derived_file(storage_key, "searchable.pdf", searchable)
        if searchable is not None
        else None
    )
    return ExtractionResult(
        text=text,
        chunks=chunks,
        preview_key=None,
        searchable_pdf_key=searchable_key,
        preview_status="ready",
        ocr_status=ocr_status,
        warnings=warnings,
    )


def _read_sheets(source: bytes, *, max_rows: int = 200) -> list[dict]:
    """读取工作簿的全部工作表。"""
    try:
        workbook = load_workbook(io.BytesIO(source), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - 损坏或加密的工作簿只返回空预览
        return []
    sheets: list[dict] = []
    try:
        for worksheet in workbook.worksheets:
            # 空行也占原表行号，不能压缩后再生成引用定位。
            rows = [
                ["" if value is None else str(value) for value in row]
                for row in worksheet.iter_rows(max_row=min(worksheet.max_row or max_rows, max_rows), values_only=True)
            ]
            sheets.append(
                {
                    "name": worksheet.title,
                    "rows": rows,
                    "truncated": worksheet.max_row is not None and worksheet.max_row > len(rows),
                }
            )
    finally:
        workbook.close()
    return sheets


def _decode(source: bytes) -> str:
    """依次尝试常见中文编码解码文本。"""
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return source.decode(encoding)
        except UnicodeDecodeError:
            continue
    return source.decode("utf-8", errors="replace")


def _chunk_plain_text(text: str, *, size: int = 420, overlap: int = 60) -> list[dict]:
    """把纯文本切分为检索块。"""
    clean = IMAGE_TOKEN_RE.sub("", text).strip()
    if not clean:
        return []
    sections = _section_chunks(clean)
    if sections:
        return _split_chunks(sections, size=size, overlap=overlap)
    return [
        {
            "content": piece,
            "locator": {"section": None},
            "page": None,
            "sheet_name": None,
            "row_from": None,
            "row_to": None,
            "ocr_used": False,
        }
        for piece in _windows(clean, size, overlap)
    ]


def _section_chunks(text: str) -> list[tuple[str, str]]:
    """按标题层级切分章节块。"""
    matches = list(HEADING_RE.finditer(text))
    if not matches:
        return []
    result: list[tuple[str, str]] = []
    if preface := text[: matches[0].start()].strip():
        result.append(("前言", preface))
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        title = match.group(2).strip()
        body = text[start:end].strip()
        if body:
            result.append((title, body))
    return result


def _split_chunks(sections: list[tuple[str, str]], *, size: int, overlap: int) -> list[dict]:
    """把长章节切到目标长度。"""
    chunks: list[dict] = []
    for title, body in sections:
        for piece in _windows(body, size, overlap):
            chunks.append(
                {
                    "content": piece,
                    "locator": {"section": title},
                    "page": None,
                    "sheet_name": None,
                    "row_from": None,
                    "row_to": None,
                    "ocr_used": False,
                }
            )
    return chunks


def _windows(text: str, size: int, overlap: int) -> list[str]:
    """生成带重叠的滑动文本窗口。"""
    if len(text) <= size:
        return [text]
    result: list[str] = []
    step = max(size - overlap, 1)
    for start in range(0, len(text), step):
        piece = text[start : start + size].strip()
        if piece:
            result.append(piece)
        if start + size >= len(text):
            break
    return result


def _load_pdf_reader():
    """加载 PDF 解析依赖。"""
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    return PdfReader


def _extract_pdf_pages(source: bytes) -> tuple[list[str], str]:
    """逐页提取 PDF 文本。"""
    reader_type = _load_pdf_reader()
    if reader_type is None:
        return [], "unavailable"
    document = reader_type(io.BytesIO(source), strict=False)
    if document.is_encrypted and not document.decrypt(""):
        return [], "unavailable"
    pages: list[str] = []
    low_pages = 0
    for page in document.pages:
        try:
            page_text = (page.extract_text() or "").strip()
        except Exception:  # noqa: BLE001 - 单个坏页不应阻断整份资料
            page_text = ""
        pages.append(page_text)
        if len(page_text) < 30:
            low_pages += 1
    return pages, "needed" if low_pages else "not_needed"


def _chunk_pdf_pages(pages: list[str], fallback_text: str, ocr_pages: set[int]) -> list[dict]:
    """把 PDF 页面内容切成检索块。"""
    chunks: list[dict] = []
    for page_number, page_text in enumerate(pages, start=1):
        for piece in _windows(page_text, 420, 60):
            chunks.append(
                {
                    "content": piece,
                    "locator": {"page": page_number},
                    "page": page_number,
                    "sheet_name": None,
                    "row_from": None,
                    "row_to": None,
                    "ocr_used": page_number in ocr_pages,
                }
            )
    if chunks:
        return chunks
    return _chunk_plain_text(fallback_text)


def _ocr_embedded_images(
    images: dict[str, ExtractedImage],
) -> tuple[list[dict], str, str, list[str]]:
    """对文档内嵌图片执行 OCR。"""
    chunks: list[dict] = []
    text_parts: list[str] = []
    warnings: list[str] = []
    attempted = 0
    succeeded = 0
    for token, image in images.items():
        attempted += 1
        text, warning = _ocr_image_bytes(image.content, image.filename)
        if warning:
            warnings.append(warning)
        if not text:
            continue
        succeeded += 1
        text_parts.append(f"内嵌图片：{text}")
        chunks.append(
            {
                "content": f"内嵌图片 {image.filename}：\n{text}",
                "locator": {"image": image.filename, "token": token},
                "page": None,
                "sheet_name": None,
                "row_from": None,
                "row_to": None,
                "ocr_used": True,
            }
        )
    return chunks, "\n\n".join(text_parts), _image_ocr_status(attempted, succeeded, warnings), _dedupe_warnings(
        warnings
    )


def _sheet_image_chunks(
    source: bytes,
    default_sheet_name: str,
) -> tuple[list[dict], str, str, list[str]]:
    """把表格图片的 OCR 结果并入块。"""
    try:
        images_by_row = xlsx_images_by_row(source)
    except (KeyError, ValueError):
        return [], "", "not_needed", []
    chunks: list[dict] = []
    text_parts: list[str] = []
    warnings: list[str] = []
    attempted = 0
    succeeded = 0
    for row_index, images in sorted(images_by_row.items()):
        for image in images:
            attempted += 1
            text, warning = _ocr_image_bytes(image.content, image.filename)
            if warning:
                warnings.append(warning)
            if not text:
                continue
            succeeded += 1
            text_parts.append(f"工作表 {default_sheet_name} 第 {row_index + 1} 行图片：{text}")
            chunks.append(
                {
                    "content": f"工作表 {default_sheet_name} 第 {row_index + 1} 行内嵌图片 {image.filename}：\n{text}",
                    "locator": {
                        "sheet": default_sheet_name,
                        "row": row_index + 1,
                        "image": image.filename,
                    },
                    "page": None,
                    "sheet_name": default_sheet_name,
                    "row_from": row_index + 1,
                    "row_to": row_index + 1,
                    "ocr_used": True,
                }
            )
    return chunks, "\n\n".join(text_parts), _image_ocr_status(attempted, succeeded, warnings), _dedupe_warnings(
        warnings
    )


def _image_ocr_status(attempted: int, succeeded: int, warnings: list[str]) -> str:
    """汇总图片 OCR 状态。"""
    if not attempted:
        return "not_needed"
    if succeeded:
        return "done"
    if warnings and all("未就绪" in warning for warning in warnings):
        return "unavailable"
    return "failed"


def _dedupe_warnings(warnings: list[str]) -> list[str]:
    """去重并保持警告顺序。"""
    return list(dict.fromkeys(warnings))


def _ocr_image_bytes(content: bytes, filename: str) -> tuple[str | None, str | None]:
    """对图片字节执行 OCR。"""
    if not library_policy.IMAGE_OCR_ENABLED:
        return None, None
    try:
        engine = library_ocr.get_engine()
    except library_ocr.OcrError as exc:
        return None, f"图片 {filename} 需要 OCR，但{exc}"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}:
        suffix = ".png"
    with tempfile.TemporaryDirectory(prefix="tracehub-image-ocr-") as temp_dir:
        image_path = Path(temp_dir) / f"image{suffix}"
        image_path.write_bytes(content)
        try:
            text = engine.image_text(
                image_path,
                languages=library_policy.OCR_LANGUAGES,
                timeout=library_policy.IMAGE_OCR_TIMEOUT_SECONDS,
            )
        except library_ocr.OcrError as exc:
            logger.warning("资料图片 OCR 失败: %s", filename, exc_info=True)
            return None, f"图片 {filename} OCR 失败：{exc}"
        return (text or None), None


def _run_ocr(storage_key: str, filename: str) -> bytes | None:
    """调用指定 OCR 引擎并捕获可读错误。"""
    try:
        engine = library_ocr.get_engine()
    except library_ocr.OcrError as exc:
        logger.warning("资料 OCR 引擎不可用: %s", exc)
        return None
    source = library_storage.read_bytes(storage_key)
    with tempfile.TemporaryDirectory(prefix="tracehub-ocr-") as temp_dir:
        source_path = Path(temp_dir) / f"source{Path(storage_key).suffix}"
        source_path.write_bytes(source)
        output = Path(temp_dir) / f"{Path(filename).stem}-ocr.pdf"
        try:
            engine.searchable_pdf(
                source_path,
                output,
                languages=library_policy.OCR_LANGUAGES,
                timeout=library_policy.OCR_TIMEOUT_SECONDS,
            )
        except library_ocr.OcrError:
            logger.warning("资料 OCR 失败: %s", filename, exc_info=True)
            return None
        return output.read_bytes()


def _convert_storage_file(storage_key: str, target_extension: str) -> bytes | None:
    """转换存储中的旧格式文件。"""
    source = library_storage.read_bytes(storage_key)
    return _convert_bytes(source, Path(storage_key).suffix, target_extension)


def _convert_bytes(source: bytes, source_extension: str, target_extension: str) -> bytes | None:
    """转换内存中的旧格式文件。"""
    with tempfile.TemporaryDirectory(prefix="tracehub-convert-") as temp_dir:
        source_path = Path(temp_dir) / f"source{source_extension}"
        source_path.write_bytes(source)
        return _convert_path(source_path, target_extension)


def _legacy_sheet_workbook_bytes(
    storage_key: str,
    source: bytes,
) -> tuple[bytes | None, str | None]:
    """把旧版表格转换为新工作簿字节。"""
    cached_key = library_storage.derived_key_if_exists(storage_key, SHEET_PREVIEW_FILENAME)
    if cached_key:
        return library_storage.read_bytes(cached_key), cached_key
    converted = _convert_bytes(source, ".xls", ".xlsx")
    if converted is None:
        return None, None
    preview_key = library_storage.write_derived_file(
        storage_key,
        SHEET_PREVIEW_FILENAME,
        converted,
    )
    return converted, preview_key


def _convert_path(source: Path, target_extension: str) -> bytes | None:
    """调用 LibreOffice 转换文件格式。"""
    binary = shutil.which(library_policy.SOFFICE_BINARY)
    if not binary:
        return None
    with tempfile.TemporaryDirectory(prefix="tracehub-office-") as temp_dir:
        output_dir = Path(temp_dir) / "out"
        profile_dir = Path(temp_dir) / "profile"
        output_dir.mkdir()
        profile_dir.mkdir()
        command = [
            binary,
            "--headless",
            f"-env:UserInstallation={profile_dir.as_uri()}",
            "--convert-to",
            target_extension,
            "--outdir",
            str(output_dir),
            str(source),
        ]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=library_policy.CONVERSION_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            logger.warning("LibreOffice 转换失败: %s", source.name, exc_info=True)
            return None
        if result.returncode != 0:
            logger.warning("LibreOffice 返回失败: %s", result.stderr[-1000:])
            return None
        converted = sorted(output_dir.glob(f"*.{target_extension}"))
        return converted[0].read_bytes() if converted else None
