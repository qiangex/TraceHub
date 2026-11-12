"""摘要与周期报表生成。"""

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope, apply_item_scope, apply_worklog_scope
from app.core.time import local_day_bounds, local_today
from app.models import Item, UpdateLog, Worklog
from app.models.enums import ITEM_CLOSED_STATUSES, ITEM_STATUS_LABELS, ITEM_TYPE_LABELS
from app.services.ai.chat import chat, is_llm_available
from app.services.ai.prompt import truncate

SUMMARY_SYSTEM_PROMPT = """你是项目台账助手。
用不超过 150 字总结这条记录的当前结论、待办事项和风险，直接给结论，不要客套。"""

REPORT_SYSTEM_PROMPT = """你是项目台账助手。
基于给定数据写一份简短周报：先给一段总体结论，再分"本期进展""工时投入""需要关注"三部分，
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


def summarize_item(db: Session, item: Item, *, user_id: int | None = None) -> dict:
    """总结单条记录的跟进时间线。"""
    logs = list(
        db.execute(
            select(UpdateLog).where(UpdateLog.item_id == item.id).order_by(UpdateLog.occurred_at.desc()).limit(50)
        ).scalars()
    )
    lines = [f"{log.occurred_at:%m-%d} {log.author.display_name if log.author else '系统'}：{log.body}" for log in logs]

    if is_llm_available(db) and lines:
        prompt = (
            f"记录标题：{item.title}\n"
            f"当前状态：{ITEM_STATUS_LABELS.get(item.status, item.status)}\n"
            f"跟进记录（从新到旧）：\n" + truncate("\n".join(lines), 40_000)
        )
        if content := chat(
            [
                {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            db=db,
            scene="ai.summarize",
            user_id=user_id,
        ):
            return {"summary": content.strip(), "source": "llm", "log_count": len(lines)}

    return {"summary": _fallback_summary(lines), "source": "fallback", "log_count": len(lines)}


def _describe(items: list[Item], limit: int = 20) -> list[str]:
    """生成报表中单条记录的可读描述。"""
    return [
        f"[{item.code}] {item.title}"
        f"（{ITEM_TYPE_LABELS.get(item.type, item.type)}"
        f"{'，' + item.project.name if item.project else ''}）"
        for item in items[:limit]
    ]


def _fallback_report_text(
    *,
    days: int,
    created: int,
    completed: int,
    open_items: int,
    overdue: int,
    worklog_days: float,
) -> str:
    """没有模型时也生成可直接发送的三段式周报正文。"""
    if overdue:
        attention = (
            f"当前有 {overdue} 条记录超期，占未闭环记录 {round(overdue / open_items * 100)}%，请优先跟进。"
        )
    elif open_items:
        attention = f"当前没有超期记录；{open_items} 条未闭环记录仍在推进。"
    else:
        attention = "当前没有超期或未闭环记录。"

    average_worklog = (Decimal(str(worklog_days)) / Decimal(days)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )

    return "\n".join(
        [
            "### 本期进展",
            f"- 近 {days} 天新增 {created} 条记录，完成 {completed} 条记录。",
            f"- 当前仍有 {open_items} 条记录未闭环。",
            "",
            "### 工时投入",
            f"- 本周期报工 {worklog_days:g} 人天，日均 {average_worklog} 人天。",
            "",
            "### 需要关注",
            f"- {attention}",
        ]
    )


def build_weekly_report(
    db: Session,
    days: int = 7,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
    user_id: int | None = None,
) -> dict:
    """生成周期报表草稿，供人工确认后发出。"""
    start_date = local_today() - timedelta(days=days - 1)
    since = _since(days)
    active = Item.deleted_at.is_(None)

    def scoped(stmt: Select) -> Select:
        """按项目和当前数据范围过滤统计查询。"""
        stmt = apply_item_scope(stmt, data_scope)
        return stmt.where(Item.project_id == project_id) if project_id is not None else stmt

    created = list(db.execute(scoped(select(Item).where(active, Item.created_at >= since))).unique().scalars())
    completed = list(
        db.execute(scoped(select(Item).where(active, Item.completed_at.is_not(None), Item.completed_at >= since)))
        .unique()
        .scalars()
    )
    open_items = list(
        db.execute(
            scoped(select(Item).where(active, Item.status.not_in(list(ITEM_CLOSED_STATUSES))))
        ).unique().scalars()
    )
    overdue = list(
        db.execute(
            scoped(
                select(Item).where(
                    active,
                    Item.status.not_in(list(ITEM_CLOSED_STATUSES)),
                    Item.due_date.is_not(None),
                    Item.due_date < local_today(),
                )
            )
        )
        .unique()
        .scalars()
    )
    worklog_stmt = select(func.coalesce(func.sum(Worklog.days), 0)).where(
        Worklog.work_date >= start_date,
        Worklog.work_date <= local_today(),
    )
    worklog_stmt = apply_worklog_scope(worklog_stmt, data_scope)
    if project_id is not None:
        worklog_stmt = worklog_stmt.where(Worklog.project_id == project_id)
    worklog_days = float(round(Decimal(db.execute(worklog_stmt).scalar_one() or 0), 2))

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
        "worklog_days": worklog_days,
    }
    fallback_text = _fallback_report_text(
        days=days,
        created=len(created),
        completed=len(completed),
        open_items=len(open_items),
        overdue=len(overdue),
        worklog_days=worklog_days,
    )
    sources = ["台账"]
    if worklog_days:
        sources.append("工时")

    if is_llm_available(db):
        detail = truncate(
            "\n\n".join(f"## {title}\n" + ("\n".join(lines) or "无") for title, lines in sections.items()),
            80_000,
        )
        worklog_text = f"报工 {worklog_days:g} 人天。"
        if content := chat(
            [
                {"role": "system", "content": REPORT_SYSTEM_PROMPT},
                {"role": "user", "content": f"{fallback_text}\n\n{worklog_text}\n\n{detail}"},
            ],
            db=db,
            scene="ai.weekly_report",
            user_id=user_id,
        ):
            return {
                "text": content.strip(),
                "stats": stats,
                "sections": sections,
                "source": "llm",
                "sources": sources,
            }

    return {
        "text": fallback_text,
        "stats": stats,
        "sections": sections,
        "source": "fallback",
        "sources": sources,
    }
