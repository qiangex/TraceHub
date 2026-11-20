"""资料导入：分发解析引擎，并把确认后的草稿写成记录。

入口固定两步：`parse_document` 只出草稿，`commit_entries` 才落库。
两步分开是因为文档排版没法保证切得准，入库前必须有人过一眼。

解析不是按固定文档模板硬切：

1. 配置模型时，Markdown / Word 优先走大模型按语义拆条和整理正文；
2. 规则负责提供日期、人天、来源等事实线索，并处理标准表头的 Excel；
3. 大模型不可用或调用失败时再退回规则，功能不会因此不可用。

`mode=auto` 在有模型时优先语义解析、失败回退规则，`rule` / `ai` 则强制走一侧。
"""

import re
from datetime import date, datetime, time
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import DataScope
from app.core.storage import get_storage
from app.models import ItemPriority, ItemStatus, ItemType, User, Worklog, WorklogKind
from app.schemas.ledger.item import ItemBrief, ItemCreate
from app.schemas.library.import_parse import (
    LibraryImportCommitRequest,
    LibraryImportOptions,
    LibraryImportParseResult,
)
from app.schemas.library.import_parse import (
    LibraryImportEntry as ParsedEntry,
)
from app.services.ai import ingest
from app.services.ai.parser import parse_text
from app.services.ledger import attachment as attachment_service
from app.services.ledger import item as item_service
from app.services.library.parsing import assets
from app.services.library.parsing.assets import ExtractedImage
from app.services.library.parsing.days import extract_days
from app.services.library.parsing.llm import is_available as is_llm_available
from app.services.library.parsing.llm import structure_text
from app.services.library.parsing.md import (
    image_marker,
    parse_markdown,
    render_markdown_with_images,
)
from app.services.library.parsing.office import (
    OLD_FORMAT_HINT,
    parse_docx,
    parse_xlsx,
    xlsx_text_with_images,
)
from app.services.library.parsing.ooxml import docx_text_with_images

MARKDOWN_EXTENSIONS = {".md", ".markdown", ".txt"}
OLD_EXTENSIONS = {".doc": ".docx", ".xls": ".xlsx"}
MODES = {"auto", "rule", "ai"}
SUPPORTED_EXTENSIONS = [".md", ".markdown", ".txt", ".docx", ".xlsx"]


def get_import_options(db: Session) -> LibraryImportOptions:
    """返回上传页需要的解析能力与格式限制。"""
    return LibraryImportOptions(
        llm_available=is_llm_available(db),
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


def _extract_text(suffix: str, source: bytes) -> tuple[str, dict[str, ExtractedImage]]:
    """把文档摊平成带图片占位的语义文本，避免内嵌二进制直接进模型上下文。"""
    if suffix in MARKDOWN_EXTENSIONS:
        return render_markdown_with_images(_decode(source))
    if suffix == ".docx":
        return docx_text_with_images(source)
    if suffix == ".xlsx":
        return xlsx_text_with_images(source)
    return "", {}


def _semantic_first(suffix: str) -> bool:
    """Markdown / Word 有模型时优先语义整理；Excel 标准表继续走规则。"""
    return suffix in MARKDOWN_EXTENSIONS or suffix == ".docx"


def parse_document(
    db: Session,
    filename: str,
    source: bytes,
    project_id: int | None = None,
    mode: str = "auto",
    data_scope: DataScope | None = None,
    user_id: int | None = None,
) -> LibraryImportParseResult:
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

    text, media = _extract_text(suffix, source)
    file_type = suffix.lstrip(".")
    warnings: list[str] = []
    import_batch = assets.create_batch()
    llm_is_available = is_llm_available(db)

    entries: list[ParsedEntry] = []
    rules_stored = False

    def parse_with_rules(*, store_images: bool = True) -> tuple[list[ParsedEntry], list[str]]:
        """用内置规则解析当前文件，并按需暂存图片。"""
        nonlocal rules_stored
        parsed, rule_warnings = (
            parse_markdown(
                _decode(source),
                filename,
                import_batch if store_images else None,
            )
            if suffix in MARKDOWN_EXTENSIONS
            else parse_docx(source, import_batch if store_images else None)
            if suffix == ".docx"
            else parse_xlsx(source, import_batch if store_images else None)
        )
        _classify(db, parsed, project_id, data_scope)
        rules_stored = rules_stored or store_images
        return parsed, rule_warnings

    try:
        prefer_llm = mode == "ai" or (
            mode == "auto" and llm_is_available and _semantic_first(suffix)
        )
        rule_hints: list[ParsedEntry] = []
        if mode == "rule" or (mode == "auto" and not prefer_llm):
            entries, file_warnings = parse_with_rules()
            warnings.extend(file_warnings)
        elif mode == "auto":
            # 规则只提供日期、人天、来源等事实线索，切条仍由模型按语义判断。
            rule_hints, _ = parse_with_rules(store_images=False)

        engine = "rule" if entries else ""

        use_llm = prefer_llm or (mode == "auto" and not entries)
        if use_llm:
            llm_entries, llm_warnings = _structure_with_llm(
                db,
                text,
                filename,
                project_id,
                data_scope,
                user_id,
                media,
                import_batch,
                rule_hints,
            )
            warnings.extend(llm_warnings)
            if llm_entries:
                entries = [*llm_entries, *_rule_fallback_entries(llm_entries, rule_hints)]
                _merge_rule_facts(entries, rule_hints)
                engine = "llm"
            elif mode == "auto" and not entries and not rules_stored:
                entries, rule_warnings = parse_with_rules()
                warnings.extend(rule_warnings)
                engine = "rule" if entries else ""

        if not entries:
            warnings.append("没能从这份文件里解析出条目，可以直接把正文贴进「记录台账」的快速记录。")

        import_id = None
        if import_batch.has_images and user_id is not None and entries:
            import_batch.finalize(user_id)
            import_id = import_batch.id
        else:
            import_batch.discard()

        return LibraryImportParseResult(
            filename=filename,
            file_type=file_type,
            char_count=len(assets.IMAGE_TOKEN_RE.sub("", text)),
            entry_count=len(entries),
            source=engine or "rule",
            llm_available=llm_is_available,
            import_id=import_id,
            entries=entries,
            warnings=warnings,
        )
    except Exception:
        import_batch.discard()
        raise


def _structure_with_llm(
    db: Session,
    text: str,
    filename: str,
    project_id: int | None,
    data_scope: DataScope | None,
    user_id: int | None,
    media: dict[str, ExtractedImage],
    import_batch: assets.DocumentImportBatch,
    rule_hints: list[ParsedEntry],
) -> tuple[list[ParsedEntry], list[str]]:
    """调用模型把文档结构化为导入草稿。"""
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
        rule_hints=_rule_hints(rule_hints),
        expected_entries=len(rule_hints),
    )
    entries = [entry for entry in (_entry_from_llm(raw) for raw in raw_entries) if entry]
    if entries:
        unused = _attach_llm_images(entries, media, import_batch)
        if unused:
            warnings.append(
                f"文档含 {unused} 张内嵌图片，大模型没有明确归属，本次未自动写入附件；"
                "可在记录详情里手工补充。"
            )
    return entries, warnings


def _rule_hints(entries: list[ParsedEntry]) -> list[dict[str, object]]:
    """给模型提供规则识别到的事实线索，明确它不是切条模板。"""
    hints: list[dict[str, object]] = []
    for entry in entries[:80]:
        if not any(
            (
                entry.days,
                entry.occurred_on,
                entry.completed_on,
                entry.source,
                entry.group,
            )
        ):
            continue
        hints.append(
            {
                "原文片段": (entry.raw_text or entry.title)[:500],
                "人天": entry.days,
                "提出日期": entry.occurred_on.isoformat() if entry.occurred_on else None,
                "完成日期": entry.completed_on.isoformat() if entry.completed_on else None,
                "来源": entry.source,
                "分组": entry.group,
            }
        )
    return hints


def _merge_rule_facts(entries: list[ParsedEntry], hints: list[ParsedEntry]) -> None:
    """把模型漏掉的日期、人天、来源按原文重合度回填，避免规则候选反过来限制切条。"""
    for entry in entries:
        source_text = entry.raw_text or f"{entry.title}\n{entry.description or ''}"
        matched = _best_rule_hint(source_text, hints)
        if matched is not None:
            if entry.days is None and matched.days is not None:
                entry.days = matched.days
                entry.estimated_days = matched.estimated_days
            if entry.occurred_on is None:
                entry.occurred_on = matched.occurred_on
            if entry.completed_on is None:
                entry.completed_on = matched.completed_on
            if entry.source is None:
                entry.source = matched.source
            if entry.group is None:
                entry.group = matched.group
        if entry.days is None:
            days = extract_days(source_text)
            if days is not None:
                entry.days = days
                entry.estimated_days = days


def _best_rule_hint(text: str, hints: list[ParsedEntry]) -> ParsedEntry | None:
    """为模型条目匹配最接近的规则线索。"""
    probe = _overlap_key(text)
    if not probe:
        return None

    best: ParsedEntry | None = None
    best_score = 0.0
    for hint in hints:
        candidate = _overlap_key(hint.raw_text or hint.title)
        if len(candidate) < 8:
            continue
        if probe in candidate or candidate in probe:
            score = 0.55 + 0.45 * min(len(probe), len(candidate)) / max(len(probe), len(candidate))
        else:
            score = SequenceMatcher(None, probe, candidate).ratio()
        if score > best_score:
            best = hint
            best_score = score
    return best if best_score >= 0.55 else None


def _rule_fallback_entries(
    llm_entries: list[ParsedEntry],
    rule_entries: list[ParsedEntry],
) -> list[ParsedEntry]:
    """模型漏掉的整段内容用规则结果补齐，避免部分请求失败后静默丢条目。"""
    llm_text = _overlap_key(
        "\n".join(
            part
            for entry in llm_entries
            for part in (entry.raw_text, entry.title, entry.description)
            if part
        )
    )
    if not llm_text:
        return list(rule_entries)

    fallbacks: list[ParsedEntry] = []
    for entry in rule_entries:
        rule_text = _overlap_key(entry.raw_text or f"{entry.title}\n{entry.description or ''}")
        if not rule_text or rule_text in llm_text:
            continue
        score = SequenceMatcher(None, rule_text, llm_text).ratio()
        if score < 0.72:
            if "rule-fallback" not in entry.matched:
                entry.matched.append("rule-fallback")
            fallbacks.append(entry)
    return fallbacks


def _overlap_key(text: str) -> str:
    """生成条目与规则线索的去重键。"""
    return re.sub(r"[\s，,、:：；;。.!！?？…—\--]+", "", text).lower()


def _attach_llm_images(
    entries: list[ParsedEntry],
    media: dict[str, ExtractedImage],
    import_batch: assets.DocumentImportBatch,
) -> int:
    """按模型保留的占位标记，把图片挂到对应条目并从展示文本里换成可读标签。"""
    used: set[str] = set()
    for entry in entries:
        fields = [entry.title, entry.description or "", entry.raw_text or ""]
        tokens = list(
            dict.fromkeys(
                match.group(0)
                for field in fields
                for match in assets.IMAGE_TOKEN_RE.finditer(field)
                if match.group(0) not in used and match.group(0) in media
            )
        )
        if tokens:
            entry.images = import_batch.add_many([media[token] for token in tokens])
            used.update(tokens)

        entry.title = _replace_image_tokens(entry.title, media, used)
        if entry.description:
            # AI 已经按要求整理过正文，这里只替换图片占位，不能再用规则删句。
            entry.description = _replace_image_tokens(entry.description, media, used).strip()
        if entry.raw_text:
            entry.raw_text = _replace_image_tokens(entry.raw_text, media, used)
    return len(media) - len(used)


def _replace_image_tokens(text: str, media: dict[str, ExtractedImage], used: set[str]) -> str:
    """把模型结果中的图片占位替换为可见标记。"""
    def replace(match: re.Match) -> str:
        """替换单个图片占位标记并记录其已被使用。"""
        token = match.group(0)
        image = media.get(token)
        if image is None:
            return ""
        used.add(token)
        return image_marker(image.filename)

    return assets.IMAGE_TOKEN_RE.sub(replace, text)


def _as_date(value: object) -> date | None:
    """把模型返回值规范为日期。"""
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
    """把模型返回值规范为半天精度人天。"""
    if value is None or isinstance(value, bool):
        return None
    try:
        days = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return days if 0 < days <= 365 else None


def _as_enum(value: object, enum: type, fallback):
    """把模型返回值规范为枚举。"""
    try:
        return enum(str(value).strip().lower())
    except (ValueError, AttributeError):
        return fallback


def _entry_from_llm(raw: dict) -> ParsedEntry | None:
    """把模型返回的一条 JSON 归一化成草稿。字段缺失或不合规就退回安全默认值。"""
    title = str(raw.get("title") or "").strip()
    if not title:
        return None
    raw_description = str(raw.get("description") or "").strip() or None
    raw_text = str(raw.get("raw_text") or "").strip() or None
    days = _as_days(raw.get("days"))

    return ParsedEntry(
        title=title[:255],
        type=_as_enum(raw.get("type"), ItemType, ItemType.FOLLOWUP),
        # 模型返回的是已整理的正文，保留原文结构和完整语义，不再做规则删句。
        description=raw_description,
        source=(str(raw["source"]).strip() if raw.get("source") else None),
        raw_text=raw_text or "\n".join(part for part in (title, raw_description) if part),
        status=_as_enum(raw.get("status"), ItemStatus, ItemStatus.PENDING),
        priority=ItemPriority.MEDIUM,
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
    payload: LibraryImportCommitRequest,
    actor: User,
    data_scope: DataScope | None = None,
    *,
    batch_owner_id: int | None = None,
    commit: bool = True,
) -> dict:
    """把确认过的草稿写成记录，可选顺手报一笔工时。"""
    created_items = []
    worklog_count = 0
    attachment_count = 0
    attachment_keys: list[str] = []
    referenced_image_keys = {
        key
        for entry in payload.entries
        for key in entry.image_keys
    }
    loaded_import = (
        assets.load_batch(payload.import_id, batch_owner_id or actor.id)
        if payload.import_id
        else None
    )
    if referenced_image_keys and loaded_import is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="缺少图片导入批次，请重新解析文档")
    if loaded_import is not None:
        missing = referenced_image_keys - loaded_import.images.keys()
        if missing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="部分图片已失效，请重新解析文档")

    try:
        for entry in payload.entries:
            item = item_service.create_item(
                db,
                ItemCreate(
                    title=entry.title,
                    type=entry.type,
                    # 记录内容可以整理；raw_text 单独保存逐字原文，供追溯。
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
                commit=False,
            )

            # create_item 用的是"现在"，文档里的日期要回填回去
            if entry.occurred_on or entry.completed_on:
                if entry.occurred_on:
                    item.created_at = _at_noon(entry.occurred_on)
                if entry.completed_on:
                    item.completed_at = _at_noon(entry.completed_on)
                db.flush()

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
                        title=item.title,
                        content=item.title,
                        note="由资料导入生成",
                    )
                )
                worklog_count += 1

            image_keys = list(dict.fromkeys(entry.image_keys))
            entry_images = [
                loaded_import.images[key]
                for key in image_keys
                if loaded_import is not None and key in loaded_import.images
            ]
            for image in entry_images:
                image_key = f"{loaded_import.prefix}/{image.key}"
                attachment = attachment_service.create_attachment(
                    db,
                    item,
                    actor,
                    filename=image.filename,
                    content=get_storage().read_bytes(image_key),
                    content_type=image.content_type,
                    commit=False,
                )
                attachment_keys.append(attachment.storage_key)
                attachment_count += 1
            if entry_images:
                item_service.add_log(
                    db,
                    item,
                    f"从导入资料附带 {len(entry_images)} 张图片",
                    actor,
                    kind="system",
                    commit=False,
                )

            created_items.append(item)

        if commit:
            db.commit()
        else:
            db.flush()
    except Exception:
        db.rollback()
        for storage_key in attachment_keys:
            attachment_service.delete_attachment_file(storage_key)
        raise
    if commit and loaded_import is not None:
        assets.discard_batch(loaded_import.prefix)

    return {
        "created": len(created_items),
        "worklogs": worklog_count,
        "attachments": attachment_count,
        "items": [ItemBrief.model_validate(item) for item in created_items],
        "_attachment_keys": attachment_keys,
        "_import_prefix": loaded_import.prefix if loaded_import is not None else None,
    }


__all__ = ["commit_entries", "get_import_options", "parse_document"]
