"""Markdown / 纯文本问题记录解析。

这一路是**确定性规则**，不调大模型：日期勾选清单这类素材本身就很有结构 ——
`## 日期 + 时段【报N天工时】` 下面跟 `- [x] 条目`，条目尾巴挂着提出人 / 来源 / 处理时间。
规则能覆盖的东西就不猜，猜的部分（类型 / 优先级）交给上层统一的分类器。
"""

import re
from base64 import b64decode
from datetime import date
from urllib.parse import unquote_to_bytes

from app.models.enums import ItemStatus
from app.schemas.document import ParsedEntry, ParsedImage
from app.services.documents.assets import DocumentImportBatch, ExtractedImage, image_token
from app.services.documents.days import extract_days, strip_days

HEADING_RE = re.compile(r"^(#{1,6})\s*(.+?)\s*$")
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(?:\[([ xX])\]\s*)?(.*)$")
DATE_RE = re.compile(r"(20\d{2})\s*[-/年]\s*(\d{1,2})\s*[-/月]\s*(\d{1,2})")
IMAGE_MD_RE = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")
IMAGE_HTML_RE = re.compile(r"<img[^>]*>", re.IGNORECASE)
HTML_IMG_SRC_RE = re.compile(r'\bsrc\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
HTML_IMG_ALT_RE = re.compile(r'\balt\s*=\s*["\']([^"\']*)["\']', re.IGNORECASE)
IMAGE_MARKER_RE = re.compile(r"\[图片：[^\]]*\]")
DATA_URI_RE = re.compile(r"^data:(image/[^;,]+)(;base64)?,(.*)$", re.IGNORECASE | re.DOTALL)
HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
DECORATION_RE = re.compile(r"\*{1,3}|~~|__")
META_BLOCK_RE = re.compile(r"【[^】]*】")
MAX_TITLE_LENGTH = 60
MIN_TITLE_LENGTH = 8
TITLE_TARGET_LENGTH = 48
DESCRIPTION_BOUNDARIES = " \t\r\n，,、:：；;。.!！?？-—（(【["
DESCRIPTION_PREFIX_TRIM = " \t\r\n，,、:：；;。.!！?？-—"
DESCRIPTION_DELIMITERS = frozenset("，,；;。.!！?？")

LEADING_MARKER_RE = re.compile(
    r"^\s*(?:问题\s*\d+\s*[：:、.]?\s*|\d{1,2}\s*[、.．)]\s*|[①-⑳]\s*|[（(]\d{1,2}[）)]\s*)"
)
LEADING_LIST_NUMBER_RE = re.compile(r"^\s*\d{1,2}\s*[、.．)]\s*")
SENTENCE_SPLIT_RE = re.compile(r"[。！？!?\n]+")
TRAILING_EXPLANATION_RE = re.compile(
    r"(?:，|,|；|;)?\s*(?:详细需求见|详细见|详见|具体见|参见|可以看文档|可看文档)[^。！？!?\n]*$"
)
LONG_PARENTHETICAL_RE = re.compile(r"[（(][^（）()]{12,}[）)]")

ACTION_WORDS = (
    "增加",
    "新增",
    "修改",
    "调整",
    "支持",
    "实现",
    "优化",
    "修复",
    "解决",
    "删除",
    "去掉",
    "统一",
    "改为",
    "允许",
    "禁止",
    "校验",
    "检测",
    "展示",
    "显示",
    "导出",
    "导入",
    "配置",
    "关联",
    "合并",
    "生成",
    "归档",
    "同步",
    "保留",
    "限制",
    "提示",
    "记录",
    "填写",
    "提交",
    "审批",
    "发布",
    "查询",
    "统计",
    "排序",
)
BUSINESS_WORDS = (
    "档案",
    "借阅",
    "审批",
    "流程",
    "文件",
    "目录",
    "数据",
    "系统",
    "接口",
    "模块",
    "页面",
    "字段",
    "用户",
    "权限",
    "密级",
    "功能",
    "按钮",
    "配置",
    "状态",
    "版本",
    "项目",
    "记录",
)
EXPLANATORY_PREFIXES = (
    "例如",
    "比如",
    "目前",
    "现在",
    "之前",
    "原来",
    "然后",
    "如果",
    "你看",
    "可以看",
    "详细见",
    "具体见",
    "下图",
    "操作方式",
)
NOISE_FRAGMENTS = (
    "说一下",
    "再测测",
    "报给张姐",
    "这个功能修改",
    "可以的",
    "你看能不能",
)

META_HINTS = (
    "提出人",
    "来源",
    "微信",
    "现场",
    "腾讯会议",
    "电话",
    "邮件",
    "中转",
    "完成时间",
    "处理时间",
    "文档记录",
    "会议",
)
SOURCES = ("微信", "现场", "腾讯会议", "电话", "邮件", "会议", "文档")


def _image_name(src: str) -> str:
    """从图片路径里取一个可读文件名。"""
    if src.lower().startswith("data:image/"):
        return "内嵌图片"
    clean = src.split("?", 1)[0].split("#", 1)[0].rstrip("/\\")
    return re.split(r"[/\\]", clean)[-1] or "未命名图片"


def image_marker(src: str, alt: str = "") -> str:
    """把图片引用换成原话里的可见占位，避免规则解析静默丢图。"""
    label = re.sub(r"\s+", " ", alt).strip() or _image_name(src)
    return f"[图片：{label[:80]}]"


def _html_image_marker(match: re.Match) -> str:
    tag = match.group(0)
    src_match = HTML_IMG_SRC_RE.search(tag)
    alt_match = HTML_IMG_ALT_RE.search(tag)
    if not src_match:
        return "[图片]"
    return image_marker(src_match.group(1), alt_match.group(1) if alt_match else "")


def count_image_refs(text: str) -> int:
    """统计 Markdown / HTML 图片引用数量。"""
    return len(IMAGE_MD_RE.findall(text)) + len(IMAGE_HTML_RE.findall(text))


def extract_inline_images(text: str) -> list[ExtractedImage]:
    """读取 Markdown / HTML 里的 data URI 图片；普通本地路径无法由浏览器一并上传。"""
    images: list[ExtractedImage] = []
    for alt, src in IMAGE_MD_RE.findall(text):
        if image := _data_uri_image(src, alt):
            images.append(image)
    for tag in IMAGE_HTML_RE.findall(text):
        src_match = HTML_IMG_SRC_RE.search(tag)
        alt_match = HTML_IMG_ALT_RE.search(tag)
        if src_match and (image := _data_uri_image(src_match.group(1), alt_match.group(1) if alt_match else "")):
            images.append(image)
    return images


def render_markdown_with_images(text: str) -> tuple[str, dict[str, ExtractedImage]]:
    """把可读取的内嵌图片换成占位标记，供大模型按语义归到对应条目。"""
    media: dict[str, ExtractedImage] = {}

    def replace(image: ExtractedImage | None, src: str, alt: str) -> str:
        if image is None:
            return image_marker(src, alt)
        token = image_token(len(media) + 1)
        media[token] = image
        return token

    def markdown_replace(match: re.Match) -> str:
        alt, src = match.group(1), match.group(2)
        return replace(_data_uri_image(src, alt), src, alt)

    def html_replace(match: re.Match) -> str:
        tag = match.group(0)
        src_match = HTML_IMG_SRC_RE.search(tag)
        if not src_match:
            return "[图片]"
        alt_match = HTML_IMG_ALT_RE.search(tag)
        alt = alt_match.group(1) if alt_match else ""
        return replace(_data_uri_image(src_match.group(1), alt), src_match.group(1), alt)

    return IMAGE_MD_RE.sub(markdown_replace, IMAGE_HTML_RE.sub(html_replace, text)), media


def _data_uri_image(src: str, alt: str = "") -> ExtractedImage | None:
    match = DATA_URI_RE.match(src.strip())
    if not match:
        return None
    content_type, encoding, payload = match.groups()
    try:
        content = b64decode(payload, validate=True) if encoding else unquote_to_bytes(payload)
    except (ValueError, TypeError):
        return None
    if not content:
        return None
    suffix = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "image/bmp": ".bmp",
        "image/svg+xml": ".svg",
    }.get(content_type.lower(), ".bin")
    filename = f"{clean_inline(alt) or '内嵌图片'}{suffix}"
    return ExtractedImage(filename=filename, content=content, content_type=content_type)


def clean_inline(text: str) -> str:
    """保留图片占位，去掉 HTML 标签和 Markdown 装饰，压掉多余空白。"""
    text = IMAGE_MD_RE.sub(lambda match: image_marker(match.group(2), match.group(1)), text)
    text = IMAGE_HTML_RE.sub(_html_image_marker, text)
    text = HTML_TAG_RE.sub("", text)
    text = DECORATION_RE.sub("", text)
    return re.sub(r"[ \t\u3000]+", " ", text).strip()


def parse_group_heading(text: str) -> dict | None:
    """解析 `## 2026-09-17周五 【报3天工时】`。不是日期分组就返回 None。"""
    match = DATE_RE.search(text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    try:
        occurred_on = date(year, month, day)
    except ValueError:
        return None

    # 分组名保留日期和时段（"2026-04-27 周一 下午"），只摘掉【报N天工时】那一段
    label = clean_inline(re.sub(r"【[^】]*报[^】]*天[^】]*】", "", text)).strip("、-— 　")
    return {
        "label": label or occurred_on.isoformat(),
        "occurred_on": occurred_on,
        "group_days": extract_days(text),
    }


def looks_like_structured_markdown(text: str) -> bool:
    """只有明确的日期分组 + 勾选清单才直接走规则，其余交给语义拆分。"""
    has_date_group = False
    has_checklist = False
    for line in text.splitlines():
        heading = HEADING_RE.match(line)
        if heading and parse_group_heading(heading.group(2)):
            has_date_group = True
        bullet = BULLET_RE.match(line)
        if bullet and bullet.group(2) is not None:
            has_checklist = True
        if has_date_group and has_checklist:
            return True
    return False


def parse_meta(text: str) -> dict:
    """抠出「提出人 / 来源 / 完成时间」这类尾巴信息。"""
    cleaned = clean_inline(text)
    meta: dict = {}

    if match := re.search(r"提出人[：:]\s*([^\s，,。；;】]+)", cleaned):
        meta["reporter"] = match.group(1)
    if match := re.search(r"中转[：:]\s*([^\s，,。；;】]+)", cleaned):
        meta["reporter"] = match.group(1)
    if match := re.search(r"(20\d{2}\s*[-/年]\s*\d{1,2}\s*[-/月]\s*\d{1,2})", cleaned):
        try:
            parts = re.split(r"[-/年/月]", match.group(1))
            meta["completed_on"] = date(int(parts[0]), int(parts[1]), int(parts[2]))
        except (ValueError, IndexError):
            pass

    source = next((word for word in SOURCES if word in cleaned), None)
    reporter = meta.get("reporter")
    if reporter and source:
        meta["source"] = f"提出人：{reporter}（{source}）"
    elif reporter:
        meta["source"] = f"提出人：{reporter}"
    elif source:
        meta["source"] = source
    return meta


def _strip_title_noise(text: str) -> str:
    """去掉元信息、工时、图片和文档引用，只留下可做标题的正文。"""
    text = _strip_description_noise(text)
    text = IMAGE_MARKER_RE.sub("", text)
    text = re.sub(r"《[^》]{0,100}\.(?:docx?|xlsx?|xls|pdf|txt)》\s*$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"[（(]?\s*\d+(?:\.\d+)?\s*天\s*[)）]?\s*[。；;]?\s*$", "", text)
    return text.strip()


def _strip_description_noise(text: str) -> str:
    """描述只去掉元信息和工时，保留图片占位等正文细节。"""
    text = META_BLOCK_RE.sub(
        lambda match: "" if any(hint in match.group(0) for hint in META_HINTS) else match.group(0),
        text,
    )
    text = strip_days(text)
    return text.strip()


def _description_key(text: str) -> str:
    """比较标题和描述时忽略空白与标点差异。"""
    return re.sub(r"[\s，,、:：；;。.!！?？…—\--]+", "", text).lower()


def _has_description_text(text: str) -> bool:
    """纯序号、标点和符号不算可读的记录内容。"""
    return any(char.isalpha() or "\u4e00" <= char <= "\u9fff" for char in text)


def make_description(text: str, title: str) -> str | None:
    """生成标题之外的补充描述，避免把同一句话再塞进内容。"""
    detail = _strip_description_noise(clean_inline(text or ""))
    clean_title = _strip_description_noise(clean_inline(title or ""))
    if not detail:
        return None
    if not clean_title or _description_key(detail) == _description_key(clean_title):
        return None

    # 标题通常是原文开头的一句话；只剥离完整标题，不能误伤同前缀的更长词语。
    if detail.lower().startswith(clean_title.lower()):
        remainder = detail[len(clean_title) :]
        if not remainder or remainder[0] in DESCRIPTION_BOUNDARIES:
            detail = remainder.lstrip(DESCRIPTION_PREFIX_TRIM)

    original_detail = detail
    detail = _remove_title_clauses(detail, clean_title)
    detail = LEADING_LIST_NUMBER_RE.sub("", detail).strip()
    detail = detail.lstrip(DESCRIPTION_PREFIX_TRIM + "\u3000").strip()

    # 去掉重复标题后只剩“1.”这类序号时，退回整理前的正文，而不是展示残片。
    if not _has_description_text(detail):
        detail = LEADING_LIST_NUMBER_RE.sub("", original_detail).strip()
        detail = detail.lstrip(DESCRIPTION_PREFIX_TRIM + "\u3000").strip()
    if _description_key(detail) == _description_key(clean_title):
        return None
    return detail if _has_description_text(detail) else None


def _remove_title_clauses(detail: str, title: str) -> str:
    """标题是摘要时，正文里重复的分句仍要剔除，只留下真正的补充信息。"""
    title_keys = {
        _description_key(clause)
        for clause in re.split(r"[，,；;。.!！?？]+", title)
        if len(_description_key(clause)) >= 4
    }
    if not title_keys:
        return detail

    parts = re.split(r"([，,；;。.!！?？])", detail)
    kept: list[str] = []
    for part in parts:
        if part in DESCRIPTION_DELIMITERS:
            kept.append(part)
        elif _description_key(part) not in title_keys:
            kept.append(part)

    detail = "".join(kept)
    detail = re.sub(r"[，,；;](?:\s*[，,；;])+", "，", detail)
    detail = re.sub(r"[，,；;]\s*([。.!！?？])", r"\1", detail)
    return detail.lstrip(DESCRIPTION_PREFIX_TRIM + "\u3000").rstrip(" \t\r\n\u3000，,；;")


def _clean_fragment(fragment: str) -> str:
    """清理一个分句里的序号、套话和不成句的残片。"""
    fragment = LEADING_MARKER_RE.sub("", fragment)
    fragment = re.sub(r"^(?:另外|此外|同时|并且|而且)[，,]?\s*", "", fragment)
    fragment = re.sub(r"^(?:目前发现|目前|现在)\s*", "", fragment)
    fragment = TRAILING_EXPLANATION_RE.sub("", fragment)
    fragment = fragment.strip(" \t，,、:：；;。.!！?？")
    return re.sub(r"\s+", " ", fragment)


def _looks_explanatory(fragment: str) -> bool:
    return fragment.startswith(EXPLANATORY_PREFIXES) or any(noise in fragment for noise in NOISE_FRAGMENTS)


def _score_fragment(fragment: str, index: int) -> float:
    """给分句打分：优先动作、业务对象和靠前的核心描述。"""
    score = 0.0
    has_action = any(word in fragment for word in ACTION_WORDS)
    if has_action:
        score += 4

    business_hits = sum(1 for word in BUSINESS_WORDS if word in fragment)
    score += min(business_hits, 4) * 0.75

    if 8 <= len(fragment) <= 36:
        score += 2
    elif len(fragment) > 52:
        score -= 2
    elif len(fragment) < 6:
        score += 0.5 if has_action else -3

    if index == 0:
        score += 1.5
    if _looks_explanatory(fragment):
        score -= 6
    if fragment in {"相关功能", "详细需求", "具体见文档"}:
        score -= 6
    return score


def _heading_title(text: str) -> str | None:
    """把「借阅申请单版式调整：」这种引导句直接作为标题。"""
    head, separator, tail = text.partition("：")
    if not separator:
        head, separator, tail = text.partition(":")
    if not separator:
        return None

    head = _clean_fragment(head)
    if any(mark in head for mark in "。！？!?"):
        return None
    if len(head) > MAX_TITLE_LENGTH:
        head = _compact_long_title(head)
    tail = tail.lstrip()
    if len(head) < MIN_TITLE_LENGTH or _looks_explanatory(head):
        return None
    if tail.startswith(("①", "②", "③", "④", "⑤", "1、", "2、", "3、")):
        return head
    if any(word in head for word in ACTION_WORDS) and len(head) <= TITLE_TARGET_LENGTH:
        return head
    return None


def _split_clauses(text: str) -> list[str]:
    """按逗号 / 分号拆句，但不切括号、书名号和引号里的内容。"""
    clauses: list[str] = []
    current: list[str] = []
    stack: list[str] = []
    quote: str | None = None
    pairs = {"）": "（", ")": "(", "】": "【", "》": "《", "]": "["}
    quotes = {"“": "”", "‘": "’"}

    for char in text:
        if quote:
            current.append(char)
            if char == quote:
                quote = None
            continue
        if char in quotes:
            quote = quotes[char]
            current.append(char)
            continue
        if char in "（(【[《":
            stack.append(char)
            current.append(char)
            continue
        if char in pairs and stack and stack[-1] == pairs[char]:
            stack.pop()
            current.append(char)
            continue
        if char in "，,；;" and not stack:
            clause = "".join(current).strip()
            if clause:
                clauses.append(clause)
            current = []
            continue
        current.append(char)

    clause = "".join(current).strip()
    if clause:
        clauses.append(clause)
    return clauses


def _candidate_fragments(text: str) -> list[str]:
    """按句号和逗号拆成候选分句；只取前几段，避免把备注和工时说明带进来。"""
    fragments: list[str] = []
    for sentence in SENTENCE_SPLIT_RE.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        for fragment in _split_clauses(sentence):
            fragment = _clean_fragment(fragment)
            if len(fragment) >= 4:
                fragments.append(fragment)
        if len(fragments) >= 10:
            break
    return fragments


def _compact_long_title(text: str) -> str:
    """长标题优先保留核心分句，并去掉冗长的补充说明。"""
    text = LONG_PARENTHETICAL_RE.sub("", text)
    text = re.sub(r"[，,；;]+", "，", text).strip(" ，,；;：:")
    return text


def make_title(text: str) -> str:
    """用确定性规则汇总标题：提取「动作 + 对象 + 关键约束」。

    这里不做生成式改写，也不依赖分词模型。规则先找引导句，再从分句里挑
    含业务动作和高价值对象的片段；这样即使原文很长，标题也会落在核心语义上，
    而不是机械截断。完整原话仍保存在 description / raw_text 中。
    """
    stripped = _strip_title_noise(clean_inline(text))
    if not stripped:
        return "未命名记录"

    if heading := _heading_title(stripped):
        if len(heading) <= MAX_TITLE_LENGTH:
            return heading

    fragments = _candidate_fragments(stripped)
    if not fragments:
        fallback = _compact_long_title(stripped)
        return fallback[:MAX_TITLE_LENGTH].rstrip() or "未命名记录"

    # 短句本身已经足够表达一件事时，保留完整语义，只去掉末尾的“详见文档”等说明。
    first_sentence = SENTENCE_SPLIT_RE.split(stripped, maxsplit=1)[0].strip()
    first_sentence = _clean_fragment(first_sentence)
    if MIN_TITLE_LENGTH <= len(first_sentence) <= MAX_TITLE_LENGTH and not _looks_explanatory(first_sentence):
        return first_sentence

    selected: list[tuple[int, str]] = []
    used_length = 0

    # 先保住正文里的第一个有效分句，避免标题只剩后半句而丢掉主语。
    lead_index = next(
        (
            index
            for index, fragment in enumerate(fragments)
            if len(fragment) >= 4 and not _looks_explanatory(fragment)
        ),
        None,
    )
    if lead_index is not None:
        lead = fragments[lead_index]
        if len(lead) > MAX_TITLE_LENGTH:
            lead = _compact_long_title(lead)
        selected.append((lead_index, lead))
        used_length = len(lead)

    # 后续按原文顺序补分句：标题要读得连贯，不能为了关键词分高就跨句拼接。
    for index, fragment in enumerate(fragments):
        if any(index == selected_index for selected_index, _ in selected):
            continue
        if _score_fragment(fragment, index) < 2.5 or _looks_explanatory(fragment):
            continue
        if len(fragment) > MAX_TITLE_LENGTH:
            fragment = _compact_long_title(fragment)
        separator_length = 1 if selected else 0
        if used_length + separator_length + len(fragment) > MAX_TITLE_LENGTH:
            continue
        selected.append((index, fragment))
        used_length += separator_length + len(fragment)
        if len(selected) == 4 or used_length >= TITLE_TARGET_LENGTH:
            break

    selected.sort(key=lambda item: item[0])
    title = "，".join(fragment for _, fragment in selected).strip(" ，,；;：:")
    if not title:
        title = _compact_long_title(first_sentence)

    if len(title) > MAX_TITLE_LENGTH:
        title = title[: MAX_TITLE_LENGTH - 1].rstrip(" ，,；;：:") + "…"
    return title or "未命名记录"


def parse_markdown(
    text: str,
    filename: str = "",
    import_batch: DocumentImportBatch | None = None,
) -> tuple[list[ParsedEntry], list[str]]:
    """解析 Markdown / 纯文本。返回 (条目, 整份文件级别的提示)。"""
    entries: list[ParsedEntry] = []
    warnings: list[str] = []
    image_count = count_image_refs(text)
    inline_image_count = len(extract_inline_images(text))

    group: dict | None = None
    section: str | None = None
    current: dict | None = None
    pending_images: list[ExtractedImage] = []
    in_code_block = False

    def flush() -> None:
        nonlocal current, pending_images
        if current is None:
            return
        body = "\n".join(current["body"]).strip()
        if body:
            entries.append(
                _to_entry(
                    current,
                    body,
                    group,
                    section,
                    _store_images(import_batch, [*pending_images, *current["images"]]),
                )
            )
            pending_images = []
        current = None

    for raw_line in text.splitlines():
        line = raw_line.rstrip()

        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            if current is not None:
                current["body"].append(line.strip())
            continue

        if in_code_block:
            if current is not None:
                current["body"].append(line)
            continue

        if heading := HEADING_RE.match(line):
            flush()
            title = heading.group(2)
            if parsed := parse_group_heading(title):
                group = parsed
                section = None
            else:
                # 非日期的一级标题是分区（如「1、问题记录」「3、统计工时」），条目不再挂分组
                section = clean_inline(title)
                group = None
            continue

        if bullet := BULLET_RE.match(line):
            # 只有落在日期分组里的条目才算问题记录；「统计工时」这类区块的列表跳过
            if group is None:
                continue
            flush()
            current = {
                "checked": bullet.group(2),
                "body": [bullet.group(3).strip()],
                "raw": [line.strip()],
                "images": extract_inline_images(line),
            }
            continue

        if current is None:
            if images := extract_inline_images(line):
                pending_images.extend(images)
            continue

        # 续行：缩进的补充说明、图片、代码块内容都并入当前条目
        if not line.strip():
            continue
        current["images"].extend(extract_inline_images(line))
        if IMAGE_HTML_RE.search(line) or IMAGE_MD_RE.search(line):
            marker = clean_inline(line.strip())
            if marker:
                current["body"].append(marker)
            current["raw"].append(line.strip())
            continue
        current["body"].append(line.strip())
        current["raw"].append(line.strip())

    flush()

    if not entries:
        warnings.append("没有解析出条目：请确认文件里有 `## 日期` 分组和 `- [x] 条目` 这样的结构。")
    if image_count:
        unresolved = max(image_count - inline_image_count, 0)
        if unresolved:
            detail = "已读取内嵌图片；" if inline_image_count else ""
            warnings.append(
                f"文档引用了 {image_count} 张图片，{detail}{unresolved} 张是本地路径或外链，"
                "文件本身没有随 Markdown 一起上传，请导入后在记录详情里补附件。"
            )
    return entries, warnings


def _to_entry(
    data: dict,
    body: str,
    group: dict | None,
    section: str | None,
    images: list[ParsedImage],
) -> ParsedEntry:
    cleaned = clean_inline(body.replace("\n", " "))
    meta = parse_meta(body)
    days = extract_days(cleaned)
    group_days = (group or {}).get("group_days")
    title = make_title(body)

    confidence = 0.45
    matched: list[str] = []
    if group:
        confidence += 0.2
        matched.append("group-date")
    if days is not None:
        confidence += 0.2
        matched.append("days")
    elif group_days is not None:
        confidence += 0.1
        matched.append("group-days")
    if meta.get("reporter"):
        confidence += 0.1
        matched.append("reporter")
    if meta.get("completed_on"):
        matched.append("completed")

    warning = None
    if days is None and group_days is None:
        warning = "没识别到人天，需要手工补估点或报工"
    elif group_days is not None:
        # 人天写在日期分组的标题上（【报N天工时】），到底是挂到哪一条、怎么分摊，机器猜不准
        warning = f"分组标题上写的是「报{group_days}天工时」，确认这笔挂到这条还是组内分摊"

    return ParsedEntry(
        # 标题看换行和代码块边界；description 只保留标题之外的补充内容。
        title=title,
        description=make_description(cleaned, title),
        source=meta.get("source") or section,
        raw_text="\n".join(data["raw"]) or cleaned,
        status=ItemStatus.DONE if (data.get("checked") or "").lower() == "x" else ItemStatus.PENDING,
        estimated_days=days,
        occurred_on=(group or {}).get("occurred_on"),
        completed_on=meta.get("completed_on"),
        days=days,
        group=(group or {}).get("label"),
        group_days=group_days,
        matched=matched,
        confidence=min(0.95, confidence),
        warning=warning,
        images=images,
    )


def _store_images(
    import_batch: DocumentImportBatch | None,
    images: list[ExtractedImage],
) -> list[ParsedImage]:
    return import_batch.add_many(images) if import_batch is not None else []
