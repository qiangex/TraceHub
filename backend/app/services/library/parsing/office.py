"""Word（.docx）与 Excel（.xlsx）解析。

这两个格式需要第三方库，所以是**可选依赖**：没装就返回一条明确的提示，
而不是让整个导入入口 500。老格式（.doc / .xls）是二进制，读不出来，直接提示另存为。
"""

import io
import re

from app.models.enums import ItemStatus
from app.schemas.library.import_parse import LibraryImportEntry as ParsedEntry
from app.schemas.library.import_parse import LibraryImportImage as ParsedImage
from app.services.library.parsing.assets import DocumentImportBatch, ExtractedImage, image_token
from app.services.library.parsing.days import extract_days
from app.services.library.parsing.md import clean_inline, make_description, make_title
from app.services.library.parsing.ooxml import docx_lines_with_images, xlsx_images_by_row

OLD_FORMAT_HINT = "老格式的 {ext} 是二进制文件，读不出内容。请在 Office / WPS 里另存为 {new} 再上传。"
MISSING_DEP_HINT = "服务端没有安装 {package}，暂时无法解析 {ext} 文件。"

# 只有序号、没有正文的段落（①②、3、）——是排版残留，不该变成一条记录
MARKER_ONLY_RE = re.compile(r"^\s*(?:[①-⑳]|\d{1,2})\s*[、.．,)）]?\s*$")
ENUMERATOR_RE = re.compile(r"^\s*(?:[①-⑳]|\d{1,2}\s*[、.．)）])\s*")
EXAMPLE_RE = re.compile(r"^\s*(?:例如|比如)[：:]?")
NEW_ITEM_PREFIXES = (
    "修改",
    "新增",
    "增加",
    "删除",
    "去掉",
    "调整",
    "优化",
    "修复",
    "解决",
    "支持",
    "实现",
    "提供",
    "统一",
    "记录",
    "根据",
)


def parse_docx(
    source: bytes,
    import_batch: DocumentImportBatch | None = None,
) -> tuple[list[ParsedEntry], list[str]]:
    """解析 .docx，并把「例如 / ①② / 冒号后的说明」并回所属条目。

    Word 里的一个需求经常被拆成多个段落：标题行、例如、枚举子项、补充说明。
    如果逐段建记录，就会把一个需求拆成五六条；这里先做结构归并，再生成草稿。
    """
    try:
        lines = docx_lines_with_images(source)
    except ImportError:
        return [], [MISSING_DEP_HINT.format(package="python-docx", ext="docx")]
    except Exception:  # noqa: BLE001 - 损坏 / 加密文档不该让整个导入 500
        return [], ["这个 Word 读不出来，可能已损坏或加了密码，请另存一份再试。"]

    entries: list[ParsedEntry] = []
    group: str | None = None
    current: dict | None = None
    pending_images: list[ExtractedImage] = []
    cleaned_lines = [clean_inline(line.text) for line in lines]

    def flush() -> None:
        """把当前 Word 条目写入结果列表。"""
        nonlocal current
        if current is None:
            return
        content = "\n".join(current["lines"]).strip()
        if content:
            days = current["days"]
            title = make_title(content)
            entries.append(
                ParsedEntry(
                    title=title,
                    description=make_description(content, title),
                    raw_text=content,
                    status=ItemStatus.PENDING,
                    estimated_days=days,
                    days=days,
                    group=group,
                    matched=["docx", "days"] if days is not None else ["docx"],
                    confidence=0.6 if days is not None else 0.4,
                    warning=None if days is not None else "没识别到人天，需要手工补估点",
                    images=_store_images(import_batch, current["images"]),
                )
            )
        current = None

    for index, (text, source_line) in enumerate(zip(cleaned_lines, lines, strict=True)):
        images = source_line.images
        if not text and images:
            if current is not None:
                current["images"].extend(images)
            else:
                pending_images.extend(images)
            continue
        if not text or MARKER_ONLY_RE.match(text):
            continue

        next_text = next((line for line in cleaned_lines[index + 1 :] if line), "")
        days = extract_days(text)
        if _looks_like_group_heading(text, next_text, days):
            flush()
            group = text.strip("：: ")
            pending_images.extend(images)
            continue

        is_example = bool(EXAMPLE_RE.match(text))
        is_enumerator = bool(ENUMERATOR_RE.match(text))
        starts_new_item = any(text.startswith(prefix) for prefix in NEW_ITEM_PREFIXES)
        intro_open = current is not None and current["intro_open"]
        enumerating = current is not None and current["enumerating"]

        attach = False
        if current is not None:
            if is_example:
                attach = True
            elif intro_open and not text.endswith(("：", ":")):
                attach = True
            elif days is None and enumerating and (is_enumerator or not starts_new_item):
                attach = True

        if not attach:
            flush()
            current = {
                "lines": [text],
                "days": days,
                "intro_open": False,
                "enumerating": False,
                "images": [*pending_images, *images],
            }
            pending_images = []
        else:
            current["lines"].append(text)
            if days is not None and current["days"] is None:
                current["days"] = days
            current["images"].extend(images)

        if current is not None:
            current["intro_open"] = text.endswith(("：", ":"))
            current["enumerating"] = current["enumerating"] or is_enumerator or is_example

    flush()

    warnings: list[str] = []
    if not entries:
        warnings.append("这个 Word 里没读到可识别的条目，确认一下正文是不是放在了文本框或图片里。")
    return entries, warnings


def _looks_like_group_heading(text: str, next_text: str, days: float | None) -> bool:
    """识别「新增需求」这类分组，而不是把冒号引导的需求标题当成分组。"""
    if days is not None or len(text) > 24 or not _looks_like_heading(text.strip()):
        return False
    plain = text.strip("：: ")
    if EXAMPLE_RE.match(plain) or ENUMERATOR_RE.match(plain):
        return False
    if len(plain) > 6 and any(plain.startswith(prefix) for prefix in NEW_ITEM_PREFIXES):
        return False
    if text.endswith(("：", ":")) and ENUMERATOR_RE.match(next_text):
        return False
    return True


def _looks_like_heading(text: str) -> bool:
    """短、没有句末标点的段落基本都是分组标题（「新增需求」「BUG修复（需尽快完成）」）。"""
    sentence_ends = ("。", "？", "！", "?", "!", "；", ";", "，", ",")
    return text.endswith(("：", ":")) or not text.endswith(sentence_ends)


HEADER_KEYS = {
    "module": ("工作内容", "模块", "工作项"),
    "sub": ("子模块", "拆分项", "子项", "明细"),
    "days": ("工作量", "人天", "工时"),
    "note": ("备注", "说明"),
}


def _cell_text(value: object) -> str:
    """把表格单元格转为去空白文本。"""
    if value is None:
        return ""
    return str(value).strip()


def _parse_days_cell(value: object) -> float | None:
    """从工作量单元格解析人天。"""
    text = _cell_text(value)
    if not text:
        return None
    match = re.search(r"[0-9]+(?:\.[0-9]+)?", text)
    if not match:
        return extract_days(text)
    try:
        return float(match.group(0))
    except ValueError:
        return None


def xlsx_rows(source: bytes) -> list[list[str]]:
    """把第一个工作表读成二维文本数组。"""
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(source), data_only=True, read_only=True)
    try:
        rows = [[_cell_text(cell) for cell in row] for row in workbook.active.iter_rows(values_only=True)]
    finally:
        workbook.close()
    return rows


def xlsx_text_with_images(source: bytes) -> tuple[str, dict[str, ExtractedImage]]:
    """输出带行内图片占位的表格文本，供语义结构化时保留图片归属。"""
    rows = xlsx_rows(source)
    try:
        images_by_row = xlsx_images_by_row(source)
    except Exception:  # noqa: BLE001 - 图片读取失败不影响表格文字
        images_by_row = {}

    media: dict[str, ExtractedImage] = {}
    blocks: list[str] = []
    for row_index, row in enumerate(rows):
        parts = [cell for cell in row if cell]
        for image in images_by_row.get(row_index, []):
            token = image_token(len(media) + 1)
            media[token] = image
            parts.append(token)
        if parts:
            blocks.append(" | ".join(parts))
    return "\n\n".join(blocks), media


def parse_xlsx(
    source: bytes,
    import_batch: DocumentImportBatch | None = None,
) -> tuple[list[ParsedEntry], list[str]]:
    """解析 .xlsx：按「工作内容 / 子模块 / 工作量（人天）」这类表头逐行映射。

    一条记录对应一个**工作内容拆分**，它下面的子模块并进描述里；
    这是工作量评估表的常见排版（模块行写人天，子项行留空）。

    已知边界：段落式需求文档里，「一件事的描述被写成好几段」时会被切成多条。
    `auto` 会让模型按语义重新判断条目边界，规则结果只作为日期、人天等事实线索，
    不会作为硬模板限制模型切条。
    """
    try:
        rows = xlsx_rows(source)
    except ImportError:
        return [], [MISSING_DEP_HINT.format(package="openpyxl", ext="xlsx")]
    except Exception:  # noqa: BLE001 - 损坏 / 加密表格不该让整个导入 500
        return [], ["这个 Excel 读不出来，可能已损坏或加了密码，请另存一份再试。"]

    warnings: list[str] = []
    header_row, columns = _find_header(rows)
    if header_row is None or "days" not in columns:
        return [], ["没找到「工作内容 / 工作量（人天）」这类表头，无法确定哪一列是人天。"]

    entries: list[ParsedEntry] = []
    current: dict | None = None
    pending_images: list[ExtractedImage] = []
    try:
        images_by_row = xlsx_images_by_row(source)
    except Exception:  # noqa: BLE001 - 图片读取失败不影响表格文本解析
        images_by_row = {}

    def flush() -> None:
        """把当前 Excel 行组写入结果列表。"""
        nonlocal current
        if current is None:
            return
        title = current["title"]
        details = "\n".join(current["details"]).strip()
        entries.append(
            ParsedEntry(
                title=title,
                description=make_description(details, title),
                raw_text="\n".join(current["raw"]),
                status=ItemStatus.PENDING,
                estimated_days=current["days"],
                days=current["days"],
                matched=["xlsx"],
                confidence=0.7,
                images=_store_images(import_batch, current["images"]),
            )
        )
        current = None

    for row_index, row in enumerate(rows[header_row + 1 :], start=header_row + 1):
        values = [_cell_text(cell) for cell in row]
        row_images = images_by_row.get(row_index, [])
        if not any(values):
            if row_images:
                if current is not None:
                    current["images"].extend(row_images)
                else:
                    pending_images.extend(row_images)
            continue
        if any("合计" in value for value in values):
            continue

        module = _pick(values, columns.get("module"))
        sub = _pick(values, columns.get("sub"))
        days = _parse_days_cell(_pick(values, columns.get("days"), raw=True))
        note = _pick(values, columns.get("note"))

        if module and days is not None:
            flush()
            current = {
                "title": module,
                "days": days,
                "details": [sub] if sub else [],
                "raw": [value for value in values if value],
                "images": [*pending_images, *row_images],
            }
            pending_images = []
            if note:
                current["details"].append(f"备注：{note}")
        elif sub:
            if current is None:
                current = {
                    "title": sub,
                    "days": None,
                    "details": [],
                    "raw": [value for value in values if value],
                    "images": [*pending_images, *row_images],
                }
                pending_images = []
            else:
                current["details"].append(sub)
                current["images"].extend(row_images)
            if note:
                current["details"].append(f"备注：{note}")
        elif row_images and current is not None:
            current["images"].extend(row_images)

    flush()
    if not entries:
        warnings.append("表里没有解析出条目。")
    return entries, warnings


def _store_images(
    import_batch: DocumentImportBatch | None,
    images: list[ExtractedImage],
) -> list[ParsedImage]:
    """暂存 Word 或 Excel 图片并返回图片信息。"""
    return import_batch.add_many(images) if import_batch is not None else []


def _pick(values: list[str], index: int | None, raw: bool = False):
    """从多个候选列中取第一个非空值。"""
    if index is None or index >= len(values):
        return None if raw else ""
    return values[index]


def _find_header(rows: list[list[str]]) -> tuple[int | None, dict[str, int]]:
    """在前若干行里找表头，并标出每类信息在第几列。"""
    for row_index, row in enumerate(rows[:10]):
        columns: dict[str, int] = {}
        for column_index, cell in enumerate(row):
            for key, keys in HEADER_KEYS.items():
                if key in columns:
                    continue
                if any(requested in cell for requested in keys):
                    columns[key] = column_index
        if "days" in columns and ("module" in columns or "sub" in columns):
            return row_index, columns
    return None, {}
