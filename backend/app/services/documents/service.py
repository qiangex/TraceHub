"""文档导入：分发解析引擎，并把确认后的草稿写成记录。

入口固定两步：`parse_document` 只出草稿，`commit_entries` 才落库。
两步分开是因为文档排版没法保证切得准，入库前必须有人过一眼。

解析是**两层**的，和现有 AI 能力一个套路：

1. 内置规则先上（Markdown 的 `## 日期 + - [x] 条目`、Excel 的表头映射都能吃得很准），
   不调模型、不花钱、结果稳定；
2. 规则切不动时才找大模型（段落散乱的需求文档、会议纪要、聊天记录），
   没配模型就只出规则结果，功能不会因此不可用。

`mode` 控制这条策略：`auto` 先用规则、切不出来才用模型；`rule` / `ai` 则强制走一侧。
"""

from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import DataScope
from app.models import ItemStatus, ItemType, Priority, User, Worklog, WorklogKind
from app.schemas.document import (
    DocumentCommitRequest,
    DocumentOptions,
    DocumentParseResult,
    ParsedEntry,
)
from app.schemas.item import ItemBrief, ItemCreate
from app.services import item_service
from app.services.ai import ingest
from app.services.ai.parser import parse_text
from app.services.documents.llm import available as llm_available
from app.services.documents.llm import structure_text
from app.services.documents.md import parse_markdown
from app.services.documents.office import (
    OLD_FORMAT_HINT,
    docx_lines,
    parse_docx,
    parse_xlsx,
    xlsx_rows,
)

MARKDOWN_EXTENSIONS = {".md", ".markdown", ".txt"}
OLD_EXTENSIONS = {".doc": ".docx", ".xls": ".xlsx"}
MODES = {"auto", "rule", "ai"}
SUPPORTED_EXTENSIONS = [".md", ".markdown", ".txt", ".docx", ".xlsx"]


def get_document_options(db: Session) -> DocumentOptions:
    """返回上传页需要的解析能力与格式限制。"""
    return DocumentOptions(
        llm_available=llm_available(db),
        max_upload_mb=settings.max_upload_mb,
        supported_extensions=SUPPORTED_EXTENSIONS,
        legacy_extensions=OLD_EXTENSIONS,
    )


def _decode(source: bytes) -> str:
    """中文文档常见 UTF-8，也有 GBK 的老文件，逐个试。"""
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return source.decode(encoding)
        except UnicodeDecodeError:
            continue
    return source.decode("utf-8", errors="replace")


def _extract_text(suffix: str, source: bytes) -> str:
    """把文档摊平成纯文本，喂给大模型用。规则解析失败时它就是唯一的原料。"""
    if suffix in MARKDOWN_EXTENSIONS:
        return _decode(source)
    if suffix == ".docx":
        return "\n".join(docx_lines(source))
    if suffix == ".xlsx":
        return "\n".join(" | ".join(cell for cell in row if cell) for row in xlsx_rows(source))
    return ""


def parse_document(
    db: Session,
    filename: str,
    source: bytes,
    project_id: int | None = None,
    mode: str = "auto",
    data_scope: DataScope | None = None,
    user_id: int | None = None,
) -> DocumentParseResult:
    """解析上传的文档，返回待确认的草稿。"""
    suffix = Path(filename or "").suffix.lower()
    if mode not in MODES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="mode 只能是 auto / rule / ai")
    if suffix in OLD_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=OLD_FORMAT_HINT.format(ext=suffix, new=OLD_EXTENSIONS[suffix]),
        )
    if suffix not in MARKDOWN_EXTENSIONS | {".docx", ".xlsx"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"暂不支持 {suffix or '这种'} 格式，请上传 md / txt / docx / xlsx。",
        )

    text = _extract_text(suffix, source)
    file_type = suffix.lstrip(".")
    warnings: list[str] = []

    entries: list[ParsedEntry] = []
    if mode in {"auto", "rule"}:
        entries, file_warnings = (
            parse_markdown(text, filename) if suffix in MARKDOWN_EXTENSIONS
            else parse_docx(source) if suffix == ".docx"
            else parse_xlsx(source)
        )
        warnings.extend(file_warnings)
        _classify(db, entries, project_id, data_scope)

    engine = "rule" if entries else ""

    # 规则切不出来（或者用户指定用模型）时，交给大模型兜底
    use_llm = mode == "ai" or (mode == "auto" and not entries)
    if use_llm:
        llm_entries, llm_warnings = _structure_with_llm(
            db,
            text,
            filename,
            project_id,
            data_scope,
            user_id,
        )
        warnings.extend(llm_warnings)
        if llm_entries:
            entries = llm_entries
            engine = "llm"

    if not entries:
        warnings.append("没能从这份文件里解析出条目，可以直接把正文贴进「记录台账」的快速记录。")

    return DocumentParseResult(
        filename=filename,
        file_type=file_type,
        char_count=len(text),
        entry_count=len(entries),
        source=engine or "rule",
        llm_available=llm_available(db),
        entries=entries,
        warnings=warnings,
    )


def _structure_with_llm(
    db: Session,
    text: str,
    filename: str,
    project_id: int | None,
    data_scope: DataScope | None,
    user_id: int | None,
) -> tuple[list[ParsedEntry], list[str]]:
    if not text.strip():
        return [], []
    context = ingest.build_context(db, project_id, data_scope)
    raw_entries, warnings = structure_text(
        text,
        projects=context["projects"],
        users=context["users"],
        tags=context["tags"],
        filename=filename,
        db=db,
        user_id=user_id,
    )
    entries = [entry for entry in (_entry_from_llm(raw) for raw in raw_entries) if entry]
    return entries, warnings


def _as_date(value: object) -> date | None:
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y年%m月%d日"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _as_days(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        days = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return days if 0 < days <= 365 else None


def _as_enum(value: object, enum: type, fallback):
    try:
        return enum(str(value).strip().lower())
    except (ValueError, AttributeError):
        return fallback


def _entry_from_llm(raw: dict) -> ParsedEntry | None:
    """把模型返回的一条 JSON 归一化成草稿。字段缺失或不合规就退回安全默认值。"""
    title = str(raw.get("title") or "").strip()
    if not title:
        return None
    description = str(raw.get("description") or "").strip() or None
    days = _as_days(raw.get("days"))

    return ParsedEntry(
        title=title[:255],
        type=_as_enum(raw.get("type"), ItemType, ItemType.FOLLOWUP),
        description=description,
        source=(str(raw["source"]).strip() if raw.get("source") else None),
        raw_text=description,
        status=_as_enum(raw.get("status"), ItemStatus, ItemStatus.PENDING),
        priority=Priority.MEDIUM,
        due_date=_as_date(raw.get("due_date")),
        estimated_days=days,
        days=days,
        occurred_on=_as_date(raw.get("occurred_on")),
        completed_on=_as_date(raw.get("completed_on")),
        group=(str(raw["group"]).strip() if raw.get("group") else None),
        matched=["llm"],
        confidence=0.65,
        warning="由大模型结构化，请逐条核对后再入库",
    )


def _classify(
    db: Session,
    entries: list[ParsedEntry],
    project_id: int | None,
    data_scope: DataScope | None,
) -> None:
    """复用记录录入那一套关键词规则，判定类型 / 优先级 / 截止日期。"""
    if not entries:
        return
    context = ingest.build_context(db, project_id, data_scope)
    for entry in entries:
        probe = f"{entry.title} {entry.description or ''}"
        result = parse_text(
            probe,
            projects=context["projects"],
            users=context["users"],
            tags=context["tags"],
        )
        entry.type = result.type
        entry.priority = result.priority
        if entry.due_date is None and result.due_date:
            entry.due_date = result.due_date
        entry.matched = list(dict.fromkeys([*entry.matched, *result.matched]))
        entry.confidence = max(entry.confidence, result.confidence)


def _at_noon(value: date) -> datetime:
    """把文档里的日期落到当天中午。

    库里时间统一存 UTC，文档里的日期是本地日历日。取中午再加时区偏移也不会串到前一天，
    这样"按创建时间筛选"时看到的还是文档里的那一天。
    """
    return datetime.combine(value, time(12, 0))


def commit_entries(
    db: Session,
    payload: DocumentCommitRequest,
    actor: User,
    data_scope: DataScope | None = None,
) -> dict:
    """把确认过的草稿写成记录，可选顺手报一笔工时。"""
    created_items = []
    worklog_count = 0

    for entry in payload.entries:
        item = item_service.create_item(
            db,
            ItemCreate(
                title=entry.title,
                type=entry.type,
                description=entry.description,
                project_id=entry.project_id or payload.project_id,
                source=entry.source,
                raw_text=entry.raw_text,
                assignee_id=entry.assignee_id or payload.assignee_id,
                status=entry.status,
                priority=entry.priority,
                due_date=entry.due_date,
                estimated_days=entry.estimated_days,
                tag_ids=entry.tag_ids,
            ),
            actor,
            data_scope=data_scope,
        )

        # create_item 用的是"现在"，文档里的日期要回填回去
        if entry.occurred_on or entry.completed_on:
            if entry.occurred_on:
                item.created_at = _at_noon(entry.occurred_on)
            if entry.completed_on:
                item.completed_at = _at_noon(entry.completed_on)
            db.commit()
            db.refresh(item)

        if payload.create_worklogs and entry.work_days:
            db.add(
                Worklog(
                    item_id=item.id,
                    project_id=item.project_id,
                    dept_id=item.dept_id,
                    user_id=actor.id,
                    work_date=entry.work_date or entry.occurred_on or item.created_at.date(),
                    days=Decimal(str(entry.work_days)),
                    kind=WorklogKind.ACTUAL,
                    content=item.title,
                    note="由文档导入生成",
                )
            )
            worklog_count += 1

        created_items.append(item)

    if worklog_count:
        db.commit()

    return {
        "created": len(created_items),
        "worklogs": worklog_count,
        "items": [ItemBrief.model_validate(item) for item in created_items],
    }


__all__ = ["commit_entries", "get_document_options", "parse_document"]
