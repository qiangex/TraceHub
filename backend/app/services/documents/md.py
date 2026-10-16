"""Markdown / 纯文本问题记录解析。

这一路是**确定性规则**，不调大模型：素材（如 0001_CDAS记录反馈的问题.md）本身就很有结构 ——
`## 日期 + 时段【报N天工时】` 下面跟 `- [x] 条目`，条目尾巴挂着提出人 / 来源 / 处理时间。
规则能覆盖的东西就不猜，猜的部分（类型 / 优先级）交给上层统一的分类器。
"""

import re
from datetime import date

from app.models.enums import ItemStatus
from app.schemas.document import ParsedEntry
from app.services.documents.days import extract_days, strip_days

HEADING_RE = re.compile(r"^(#{1,6})\s*(.+?)\s*$")
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(?:\[([ xX])\]\s*)?(.*)$")
DATE_RE = re.compile(r"(20\d{2})\s*[-/年]\s*(\d{1,2})\s*[-/月]\s*(\d{1,2})")
IMAGE_MD_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
IMAGE_HTML_RE = re.compile(r"<img[^>]*>", re.IGNORECASE)
HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
DECORATION_RE = re.compile(r"\*{1,3}|~~|__")
META_BLOCK_RE = re.compile(r"【[^】]*】")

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


def clean_inline(text: str) -> str:
    """去掉图片、HTML 标签和 Markdown 装饰，压掉多余空白。"""
    text = IMAGE_MD_RE.sub("", text)
    text = IMAGE_HTML_RE.sub("", text)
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


def make_title(text: str) -> str:
    """从条目的整段正文里取一句能当标题的话。"""
    # 先去元信息块，再去（N天）这类工时标注，最后去编号前缀
    stripped = META_BLOCK_RE.sub(lambda m: "" if any(hint in m.group(0) for hint in META_HINTS) else m.group(0), text)
    stripped = strip_days(stripped)
    stripped = re.sub(r"^\s*\d+\s*[、.．)]\s*", "", stripped).strip()

    # 结尾的书名号引用（《某某需求文档.docx》）不进标题；但只在摘掉之后还剩得下东西时才摘。
    # 注意这里只处理《》，【】里可能是正文（"①【分类编码等于…】"），摘掉就只剩个序号了。
    without_reference = re.sub(r"《[^》]{0,80}》\s*$", "", stripped).strip()
    if len(without_reference) >= 6:
        stripped = without_reference

    head = re.split(r"[。！？!?\n]", stripped, maxsplit=1)[0].strip()
    head = head.strip(" ，,、:：;；")
    if len(head) > 100:
        head = head[:97] + "…"
    return head or clean_inline(text)[:100] or "未命名记录"


def parse_markdown(text: str, filename: str = "") -> tuple[list[ParsedEntry], list[str]]:
    """解析 Markdown / 纯文本。返回 (条目, 整份文件级别的提示)。"""
    entries: list[ParsedEntry] = []
    warnings: list[str] = []

    group: dict | None = None
    section: str | None = None
    current: dict | None = None
    in_code_block = False

    def flush() -> None:
        nonlocal current
        if current is None:
            return
        body = "\n".join(current["body"]).strip()
        if body:
            entries.append(_to_entry(current, body, group, section))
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
            }
            continue

        if current is None:
            continue

        # 续行：缩进的补充说明、图片、代码块内容都并入当前条目
        if not line.strip():
            continue
        if IMAGE_HTML_RE.search(line) or IMAGE_MD_RE.search(line):
            current["raw"].append(line.strip())
            continue
        current["body"].append(line.strip())
        current["raw"].append(line.strip())

    flush()

    if not entries:
        warnings.append("没有解析出条目：请确认文件里有 `## 日期` 分组和 `- [x] 条目` 这样的结构。")
    return entries, warnings


def _to_entry(data: dict, body: str, group: dict | None, section: str | None) -> ParsedEntry:
    cleaned = clean_inline(body.replace("\n", " "))
    meta = parse_meta(body)
    days = extract_days(cleaned)
    group_days = (group or {}).get("group_days")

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
        title=make_title(cleaned),
        description=cleaned or None,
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
    )
