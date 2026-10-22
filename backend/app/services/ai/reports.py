"""摘要与周期报表生成。"""

from datetime import datetime, timedelta

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope, apply_item_scope
from app.core.time import local_day_bounds, local_today
from app.models import Item, UpdateLog
from app.models.enums import CLOSED_STATUSES, ITEM_STATUS_LABELS, ITEM_TYPE_LABELS
from app.services.ai.provider import chat, llm_available

SUMMARY_SYSTEM_PROMPT = """你是项目台账助手。
用不超过 150 字总结这条记录的当前结论、待办事项和风险，直接给结论，不要客套。"""

REPORT_SYSTEM_PROMPT = """你是项目台账助手。
基于给定数据写一份简短周报：先给一段总体结论，再分"本周进展"和"需要关注"两部分，
突出超期项和风险。只使用给定数据，不要编造。"""


def _since(days: int) -> datetime:
    """把"最近 N 天"换算成起始时间戳。"""
    return local_day_bounds(local_today() - timedelta(days=days - 1))[0]


def render_markdown(report: dict) -> str:
    """把周报结果拼成一段可直接发出去的 Markdown。

    正文之后附三段明细，方便贴到群里或邮件里自证数据来源。
    """
    lines = [report.get("text", "").strip(), ""]
    for title, entries in (report.get("sections") or {}).items():
        lines.append(f"## {title}")
        if entries:
            lines.extend(f"- {entry}" for entry in entries)
        else:
            lines.append("- 无")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _fallback_summary(lines: list[str], limit: int = 5) -> str:
    """没有模型时的抽取式摘要：取最近的几条跟进记录。"""
    if not lines:
        return "暂无跟进记录。"
    picked = lines[:limit]
    body = "\n".join(f"- {line}" for line in picked)
    more = f"\n\n（共 {len(lines)} 条跟进记录，以上为最近 {len(picked)} 条）" if len(lines) > limit else ""
    return f"最近进展：\n{body}{more}"


def summarize_item(db: Session, item: Item) -> dict:
    """总结单条记录的跟进时间线。"""
    logs = list(
        db.execute(
            select(UpdateLog).where(UpdateLog.item_id == item.id).order_by(UpdateLog.occurred_at.desc()).limit(50)
        ).scalars()
    )
    lines = [f"{log.occurred_at:%m-%d} {log.author.display_name if log.author else '系统'}：{log.body}" for log in logs]

    if llm_available() and lines:
        prompt = (
            f"记录标题：{item.title}\n"
            f"当前状态：{ITEM_STATUS_LABELS.get(item.status, item.status)}\n"
            f"跟进记录（从新到旧）：\n" + "\n".join(lines)
        )
        if content := chat(
            [
                {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
        ):
            return {"summary": content.strip(), "source": "llm", "log_count": len(lines)}

    return {"summary": _fallback_summary(lines), "source": "fallback", "log_count": len(lines)}


def _describe(items: list[Item], limit: int = 20) -> list[str]:
    return [
        f"[{item.code}] {item.title}"
        f"（{ITEM_TYPE_LABELS.get(item.type, item.type)}"
        f"{'，' + item.project.name if item.project else ''}）"
        for item in items[:limit]
    ]


def weekly_report(
    db: Session,
    days: int = 7,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
) -> dict:
    """生成周期报表草稿，供人工确认后发出。"""
    since = _since(days)
    active = Item.deleted_at.is_(None)

    def scoped(stmt: Select) -> Select:
        stmt = apply_item_scope(stmt, data_scope)
        return stmt.where(Item.project_id == project_id) if project_id is not None else stmt

    created = list(db.execute(scoped(select(Item).where(active, Item.created_at >= since))).unique().scalars())
    completed = list(
        db.execute(scoped(select(Item).where(active, Item.completed_at.is_not(None), Item.completed_at >= since)))
        .unique()
        .scalars()
    )
    open_items = list(
        db.execute(scoped(select(Item).where(active, Item.status.not_in(list(CLOSED_STATUSES))))).unique().scalars()
    )
    overdue = list(
        db.execute(
            scoped(
                select(Item).where(
                    active,
                    Item.status.not_in(list(CLOSED_STATUSES)),
                    Item.due_date.is_not(None),
                    Item.due_date < local_today(),
                )
            )
        )
        .unique()
        .scalars()
    )

    sections = {
        "新增": _describe(created),
        "已完成": _describe(completed),
        "超期中": _describe(overdue),
    }
    stats = {
        "days": days,
        "created": len(created),
        "completed": len(completed),
        "open": len(open_items),
        "overdue": len(overdue),
    }
    fallback_text = (
        f"近 {days} 天：新增 {len(created)} 条，完成 {len(completed)} 条，"
        f"当前未闭环 {len(open_items)} 条，其中超期 {len(overdue)} 条。"
    )

    if llm_available():
        detail = "\n\n".join(f"## {title}\n" + ("\n".join(lines) or "无") for title, lines in sections.items())
        if content := chat(
            [
                {"role": "system", "content": REPORT_SYSTEM_PROMPT},
                {"role": "user", "content": f"{fallback_text}\n\n{detail}"},
            ]
        ):
            return {"text": content.strip(), "stats": stats, "sections": sections, "source": "llm"}

    return {"text": fallback_text, "stats": stats, "sections": sections, "source": "fallback"}
