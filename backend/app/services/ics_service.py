"""把未闭环记录的截止日期导成日历订阅（ICS）。

日历客户端订阅这个地址，就能在系统日历里看到"哪天该交什么"，不用天天回台账翻。
按 RFC 5545 的硬要求实现：CRLF 换行、逗号/分号/反斜杠转义、超过 75 字节折行。
"""

from collections.abc import Iterable
from datetime import datetime, timedelta

from app.db.base import utcnow
from app.models import Item
from app.models.enums import ITEM_STATUS_LABELS, PRIORITY_LABELS

# RFC 5545 6.1：一行不超过 75 个八位组，续行以一个空格开头
MAX_LINE_OCTETS = 75
PRODID = "-//TraceHub//记录到期日历//CN"


def escape_text(value: str) -> str:
    """转义 ICS 属性值里的特殊字符。"""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def fold_line(line: str) -> str:
    """按 UTF-8 字节折行，保证不会把一个汉字切成两半。"""
    if len(line.encode("utf-8")) <= MAX_LINE_OCTETS:
        return line

    chunks: list[str] = []
    current = ""
    limit = MAX_LINE_OCTETS
    for char in line:
        if len(current.encode("utf-8")) + len(char.encode("utf-8")) > limit:
            chunks.append(current)
            current = ""
            # 续行开头的空格也占一个字节
            limit = MAX_LINE_OCTETS - 1
        current += char
    chunks.append(current)
    return "\r\n ".join(chunks)


def _description(item: Item) -> str:
    parts = [
        f"编号：{item.code}",
        f"状态：{ITEM_STATUS_LABELS[item.status]}",
        f"优先级：{PRIORITY_LABELS[item.priority]}",
    ]
    if item.project is not None:
        parts.append(f"项目：{item.project.name}")
    if item.assignee is not None:
        parts.append(f"负责人：{item.assignee.display_name}")
    return "\n".join(parts)


def build_calendar(
    items: Iterable[Item],
    *,
    calendar_name: str = "TraceHub 记录到期",
    now: datetime | None = None,
) -> str:
    """生成整份 ICS 文本。只带截止日期，做成全天事件。"""
    stamp = (now or utcnow()).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_text(calendar_name)}",
    ]

    for item in items:
        if item.due_date is None:
            continue
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:tracehub-item-{item.id}@tracehub",
                f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{item.due_date.strftime('%Y%m%d')}",
                # 全天事件的结束日期是闭区间之外的那天，日历才会画成一天
                f"DTEND;VALUE=DATE:{(item.due_date + timedelta(days=1)).strftime('%Y%m%d')}",
                f"SUMMARY:{escape_text(f'[{item.code}] {item.title}')}",
                f"DESCRIPTION:{escape_text(_description(item))}",
                "TRANSP:TRANSPARENT",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"
