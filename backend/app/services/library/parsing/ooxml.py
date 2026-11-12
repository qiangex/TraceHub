"""从 Word / Excel 的 OOXML 包中提取正文顺序和内嵌图片。"""

import mimetypes
import posixpath
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import unquote
from xml.etree import ElementTree

from app.core.config import settings
from app.services.library.parsing.assets import ExtractedImage, image_token

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
V_NS = "urn:schemas-microsoft-com:vml"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XDR_NS = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

W_P = f"{{{W_NS}}}p"
W_TBL = f"{{{W_NS}}}tbl"
W_TR = f"{{{W_NS}}}tr"
W_TC = f"{{{W_NS}}}tc"
W_T = f"{{{W_NS}}}t"
W_TAB = f"{{{W_NS}}}tab"
W_BR = f"{{{W_NS}}}br"
W_CR = f"{{{W_NS}}}cr"
A_BLIP = f"{{{A_NS}}}blip"
V_IMAGEDATA = f"{{{V_NS}}}imagedata"
R_EMBED = f"{{{R_NS}}}embed"
R_ID = f"{{{R_NS}}}id"


@dataclass(frozen=True)
class DocxLine:
    """Word 文档中的一行文本。"""
    text: str
    images: list[ExtractedImage]


def docx_lines_with_images(source: bytes) -> list[DocxLine]:
    """按正文顺序返回段落/表格行，并把同一段里的图片挂到该行。"""
    with zipfile.ZipFile(_bytes_io(source)) as archive:
        document_root = ElementTree.fromstring(archive.read("word/document.xml"))
        relationships = _relationships(archive, "word/document.xml")
        body = document_root.find(f"{{{W_NS}}}body")
        if body is None:
            return []

        lines: list[DocxLine] = []
        for child in body:
            if child.tag == W_P:
                lines.append(
                    DocxLine(
                        text=_paragraph_text(child),
                        images=_element_images(child, relationships, archive, "word"),
                    )
                )
            elif child.tag == W_TBL:
                lines.extend(_table_lines(child, relationships, archive))
        return lines


def docx_text_with_images(source: bytes) -> tuple[str, dict[str, ExtractedImage]]:
    """按正文顺序输出带图片占位的文本，供语义结构化时保留图片归属。"""
    lines = docx_lines_with_images(source)
    media: dict[str, ExtractedImage] = {}
    blocks: list[str] = []
    for line in lines:
        tokens: list[str] = []
        for image in line.images:
            token = image_token(len(media) + 1)
            media[token] = image
            tokens.append(token)
        if not line.text and tokens and blocks:
            blocks[-1] = f"{blocks[-1]}\n{' '.join(tokens)}"
        elif line.text or tokens:
            parts = ([line.text] if line.text else []) + tokens
            blocks.append("\n".join(parts))
    return "\n\n".join(blocks), media


def xlsx_images_by_row(source: bytes) -> dict[int, list[ExtractedImage]]:
    """返回第一个工作表中按 0 开始的行号索引的内嵌图片。"""
    with zipfile.ZipFile(_bytes_io(source)) as archive:
        sheet_path = _first_sheet_path(archive)
        if not sheet_path:
            return {}
        sheet_root = ElementTree.fromstring(archive.read(sheet_path))
        drawing = sheet_root.find(f".//{{{S_NS}}}drawing")
        if drawing is None:
            return {}
        drawing_id = drawing.get(R_ID)
        if not drawing_id:
            return {}

        sheet_relationships = _relationships(archive, sheet_path)
        drawing_target = sheet_relationships.get(drawing_id)
        if not drawing_target or drawing_target[1]:
            return {}
        drawing_path = _resolve_part(_part_dir(sheet_path), drawing_target[0])
        if not drawing_path or drawing_path not in archive.namelist():
            return {}

        drawing_root = ElementTree.fromstring(archive.read(drawing_path))
        drawing_relationships = _relationships(archive, drawing_path)
        result: dict[int, list[ExtractedImage]] = {}
        anchor_tags = {
            f"{{{XDR_NS}}}twoCellAnchor",
            f"{{{XDR_NS}}}oneCellAnchor",
        }
        for anchor in drawing_root.iter():
            if anchor.tag not in anchor_tags:
                continue
            row = anchor.find(f"{{{XDR_NS}}}from/{{{XDR_NS}}}row")
            if row is None or not (row.text or "").strip().isdigit():
                continue
            images = _element_images(
                anchor,
                drawing_relationships,
                archive,
                _part_dir(drawing_path),
            )
            if images:
                result.setdefault(int(row.text or 0), []).extend(images)
        return result


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    """提取 Word 段落文本。"""
    parts: list[str] = []
    for node in paragraph.iter():
        if node.tag == W_T and node.text:
            parts.append(node.text)
        elif node.tag == W_TAB:
            parts.append("\t")
        elif node.tag in {W_BR, W_CR}:
            parts.append("\n")
    return "".join(parts).strip()


def _table_lines(
    table: ElementTree.Element,
    relationships: dict[str, tuple[str, bool]],
    archive: zipfile.ZipFile,
) -> list[DocxLine]:
    """把 Word 表格转换为文本行。"""
    lines: list[DocxLine] = []
    for row in table.findall(W_TR):
        cells: list[str] = []
        images: list[ExtractedImage] = []
        for cell in row.findall(W_TC):
            cell_text = "\n".join(_paragraph_text(paragraph) for paragraph in cell.iter(W_P)).strip()
            if cell_text:
                cells.append(cell_text)
            images.extend(_element_images(cell, relationships, archive, "word"))
        text = "；".join(dict.fromkeys(cells))
        lines.append(DocxLine(text=text, images=images))
    return lines


def _element_images(
    element: ElementTree.Element,
    relationships: dict[str, tuple[str, bool]],
    archive: zipfile.ZipFile,
    base_dir: str,
) -> list[ExtractedImage]:
    """提取 XML 元素关联的内嵌图片。"""
    images: list[ExtractedImage] = []
    seen: set[str] = set()
    for node in element.iter():
        if node.tag == A_BLIP:
            relation_id = node.get(R_EMBED)
        elif node.tag == V_IMAGEDATA:
            relation_id = node.get(R_ID)
        else:
            continue
        if not relation_id or relation_id in seen:
            continue
        relation = relationships.get(relation_id)
        if not relation or relation[1]:
            continue
        target, external = relation
        if external:
            continue
        part_path = _resolve_part(base_dir, target)
        if not part_path or part_path not in archive.namelist():
            continue
        info = archive.getinfo(part_path)
        if info.file_size > settings.max_upload_mb * 1024 * 1024:
            continue

        filename = PurePosixPath(unquote(target)).name or PurePosixPath(part_path).name
        images.append(
            ExtractedImage(
                filename=filename,
                content=archive.read(part_path),
                content_type=mimetypes.guess_type(filename)[0],
            )
        )
        seen.add(relation_id)
    return images


def _relationships(archive: zipfile.ZipFile, part_path: str) -> dict[str, tuple[str, bool]]:
    """读取 OOXML 关系文件。"""
    rels_path = _rels_path(part_path)
    if rels_path not in archive.namelist():
        return {}
    root = ElementTree.fromstring(archive.read(rels_path))
    result: dict[str, tuple[str, bool]] = {}
    for relation in root.findall(f"{{{PKG_REL_NS}}}Relationship"):
        relation_id = relation.get("Id")
        target = relation.get("Target")
        if not relation_id or not target:
            continue
        result[relation_id] = (unquote(target), relation.get("TargetMode") == "External")
    return result


def _first_sheet_path(archive: zipfile.ZipFile) -> str | None:
    """找到工作簿首个工作表路径。"""
    workbook_path = "xl/workbook.xml"
    if workbook_path not in archive.namelist():
        return None
    root = ElementTree.fromstring(archive.read(workbook_path))
    sheet = root.find(f".//{{{S_NS}}}sheet")
    relation_id = sheet.get(R_ID) if sheet is not None else None
    relationships = _relationships(archive, workbook_path)
    relation = relationships.get(relation_id) if relation_id else None
    if relation and not relation[1]:
        return _resolve_part("xl", relation[0])
    return "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in archive.namelist() else None


def _resolve_part(base_dir: str, target: str) -> str | None:
    """解析 OOXML 包内的相对部件路径。"""
    clean = target.replace("\\", "/")
    path = (
        posixpath.normpath(clean.lstrip("/"))
        if clean.startswith("/")
        else posixpath.normpath(posixpath.join(base_dir, clean))
    )
    return None if path.startswith("../") or path.startswith("/") else path


def _part_dir(part_path: str) -> str:
    """返回 OOXML 部件所在目录。"""
    return posixpath.dirname(part_path)


def _rels_path(part_path: str) -> str:
    """返回 OOXML 部件的关系文件路径。"""
    return posixpath.join(_part_dir(part_path), "_rels", f"{posixpath.basename(part_path)}.rels")


def _bytes_io(source: bytes):
    """把字节包装为可定位文件对象。"""
    from io import BytesIO

    return BytesIO(source)
