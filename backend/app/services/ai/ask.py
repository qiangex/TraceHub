"""问答式检索。

做法：先把问题拆成查询条件，再用条件查库，最后用查到的记录组织回答。
不把库丢给大模型自由发挥——那样答错了无法追溯。所以：

1. 规则解析永远是第一步，解析出的条件会回传给前端展示（"我按这些条件查的"）；
2. 有大模型时，让它把检索结果改写成更自然的回答，但不允许它引入库外的信息；
3. 没有大模型时，直接输出结构化回答。
"""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope, apply_project_scope, can_access_user
from app.core.time import local_day_bounds, local_today, to_local_date
from app.models import Item, Project, User
from app.models.enums import (
    ITEM_CLOSED_STATUSES,
    ITEM_STATUS_LABELS,
    ITEM_TYPE_LABELS,
    ItemStatus,
    ItemType,
)
from app.services.ai.chat import chat, is_llm_available
from app.services.ai.prompt import truncate
from app.services.ledger.item import ItemFilters, list_items
from app.services.library.search import DocumentHitData, search_documents

MAX_RELATIVE_DAYS = 3650

OPEN_STATUSES = [status for status in ItemStatus if status not in ITEM_CLOSED_STATUSES]

ASK_SYSTEM_PROMPT = """你是项目台账的查询助手。
用户问了一个关于项目记录的问题，系统已经查到了相关记录。
请基于给定的记录回答，要求：
1. 第一句先直接回答"是/否"或给出数量结论；
2. 需要时再列关键记录（用 编号 + 标题 的形式）；
3. 只使用给定记录，不要补充记录里没有的信息，不要编造编号；
4. 不超过 200 字，不要客套。"""


@dataclass
class ParsedQuery:
    """问题解析结果：条件 + 人话说明。"""

    filters: ItemFilters = field(default_factory=ItemFilters)
    conditions: list[str] = field(default_factory=list)


def _week_bounds(offset_weeks: int) -> tuple[date, date]:
    """offset_weeks=0 本周，-1 上周。周一为一周开始。"""
    today = local_today()
    start = today - timedelta(days=today.weekday()) + timedelta(weeks=offset_weeks)
    return start, start + timedelta(days=6)


def _month_bounds(offset_months: int) -> tuple[date, date]:
    """返回相对月份的首尾日期。"""
    today = local_today()
    year, month = today.year, today.month + offset_months
    year += (month - 1) // 12
    month = (month - 1) % 12 + 1
    start = date(year, month, 1)
    next_start = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return start, next_start - timedelta(days=1)


def _apply_time_range(text: str, parsed: ParsedQuery) -> None:
    """时间词既能修饰"提出时间"，也能修饰"到期时间"，靠上下文判断。

    "上周提的需求" → 按提出时间过滤；"今天到期的记录" → 按截止日期过滤。
    """
    today = local_today()
    filters = parsed.filters
    targets_due = any(word in text for word in ("到期", "截止", "deadline", "交付"))

    def set_range(start: date, end: date, label: str) -> None:
        """按提问语境写入提出时间或到期时间范围。"""
        if targets_due:
            filters.due_after = start
            filters.due_before = end
            parsed.conditions.append(f"到期时间：{label}")
        else:
            # 起始/结束是本地日历日，落库比较时要换算成 UTC 时间区间
            filters.created_after = local_day_bounds(start)[0]
            filters.created_before = local_day_bounds(end)[1]
            parsed.conditions.append(f"提出时间：{label}")

    if match := re.search(r"最近\s*(\d+)\s*天|近\s*(\d+)\s*天|过去\s*(\d+)\s*天", text):
        days = int(next(group for group in match.groups() if group))
        if not 1 <= days <= MAX_RELATIVE_DAYS:
            # 超出业务可解释范围的时间词不参与检索，避免日期溢出导致 500。
            return
        set_range(today - timedelta(days=days - 1), today, f"最近 {days} 天")
        return
    if "上周" in text or "上个星期" in text:
        start, end = _week_bounds(-1)
        set_range(start, end, f"上周（{start} ~ {end}）")
    elif "本周" in text or "这周" in text or "这个星期" in text:
        start, _ = _week_bounds(0)
        set_range(start, today, f"本周（{start} 起）")
    elif "上个月" in text or "上月" in text:
        start, end = _month_bounds(-1)
        set_range(start, end, f"上月（{start} ~ {end}）")
    elif "本月" in text or "这个月" in text:
        start, _ = _month_bounds(0)
        set_range(start, today, f"本月（{start} 起）")
    elif "今天" in text:
        set_range(today, today, "今天")
    elif "昨天" in text:
        yesterday = today - timedelta(days=1)
        set_range(yesterday, yesterday, "昨天")


def _apply_status(text: str, parsed: ParsedQuery) -> None:
    """把问题中的状态词写入筛选条件。"""
    filters = parsed.filters

    closed_signals = ("处理完", "做完", "闭环", "完成", "搞定", "解决完")
    open_signals = ("没处理", "未处理", "没完成", "未完成", "没做完", "没闭环", "未闭环", "还没", "没搞定")

    if any(signal in text for signal in open_signals):
        filters.status = list(OPEN_STATUSES)
        parsed.conditions.append("状态：未闭环")
        return
    if any(signal in text for signal in closed_signals):
        filters.status = list(ITEM_CLOSED_STATUSES)
        parsed.conditions.append("状态：已闭环")
        return

    for status, label in ITEM_STATUS_LABELS.items():
        if label in text:
            filters.status = [status]
            parsed.conditions.append(f"状态：{label}")
            return


def _apply_type(text: str, parsed: ParsedQuery) -> None:
    """把问题中的记录类型写入筛选条件。"""
    filters = parsed.filters
    signals: list[tuple[ItemType, tuple[str, ...]]] = [
        (ItemType.ISSUE, ("问题", "整改", "bug", "缺陷", "故障", "报错")),
        (ItemType.REQUIREMENT, ("需求", "要加", "要做", "新功能")),
        (ItemType.FOLLOWUP, ("跟进", "待确认", "待定")),
    ]
    for item_type, keywords in signals:
        if any(keyword in text for keyword in keywords):
            filters.type = [item_type]
            parsed.conditions.append(f"类型：{ITEM_TYPE_LABELS[item_type]}")
            return


def _apply_scope(db: Session, text: str, parsed: ParsedQuery, data_scope: DataScope | None) -> None:
    """把范围、逾期、停滞、项目和人员条件写入查询。"""
    filters = parsed.filters

    if any(keyword in text for keyword in ("超期", "逾期", "过期", "拖了")):
        filters.overdue_only = True
        parsed.conditions.append("只看已超期")
    if any(keyword in text for keyword in ("停滞", "没更新", "没人管", "没人动")):
        filters.stale_only = True
        parsed.conditions.append("只看长期无更新")

    # 项目名和成员名按库里的真实数据匹配，不从问题文本里猜。
    # 一律取「出现的最长名」，与 parser 的 _match_longest 口径一致，
    # 避免把「项目A2」误判成「项目A」。项目和成员分开找最长，互不影响。
    # 名称候选也按数据范围过滤：不在可见范围内的项目 / 成员不该出现在解析结果里，
    # 否则受限用户能通过问答反推出范围外的项目名和人员名。
    projects = [
        project
        for project in db.execute(apply_project_scope(select(Project), data_scope)).scalars()
        if project.name and project.name in text
    ]
    if projects:
        best_project = max(projects, key=lambda project: len(project.name))
        filters.project_id = best_project.id
        parsed.conditions.append(f"项目：{best_project.name}")

    users = [
        user
        for user in db.execute(select(User).where(User.is_active.is_(True))).scalars()
        if (user.display_name or "")
        and len(user.display_name) >= 2
        and user.display_name in text
        and can_access_user(user, data_scope)
    ]
    if users:
        best_user = max(users, key=lambda user: len(user.display_name))
        filters.assignee_id = best_user.id
        parsed.conditions.append(f"负责人：{best_user.display_name}")


def parse_question(db: Session, question: str, data_scope: DataScope | None = None) -> ParsedQuery:
    """把自然语言问题解析为结构化筛选条件。"""
    parsed = ParsedQuery()
    _apply_time_range(question, parsed)
    _apply_status(question, parsed)
    _apply_type(question, parsed)
    _apply_scope(db, question, parsed, data_scope)

    # 一条条件都没解析出来时，退化成关键词检索，至少不空手而归
    if not parsed.conditions:
        keyword = _strip_particles(question)
        if keyword:
            parsed.filters.keyword = keyword
            parsed.conditions.append(f"关键词：{keyword}")
    return parsed


PARTICLES = ("请问", "帮我", "查一下", "查查", "看看", "有哪些", "多少", "了吗", "呢", "？", "?", "的")

DOCUMENT_INTENT_KEYWORDS = (
    "资料",
    "原文",
    "文档",
    "文件",
    "规范",
    "附件",
    "资料库",
    "会议纪要",
    "接口文档",
    "方案",
)

DOCUMENT_QUERY_SEPARATORS = (
    "里的",
    "中的",
    "里面",
    "里",
    "中",
    "之中",
    "关于",
    "有关",
    "提到",
    "说到",
    "涉及",
    "有哪些",
    "哪些",
    "什么",
    "怎么",
    "如何",
    "帮我",
    "请问",
    "查一下",
    "查查",
    "看看",
)

DOCUMENT_QUERY_NOISE = {"资料", "文档", "文件", "原文", "附件", "资料库", "要求", "内容"}


def _strip_particles(question: str) -> str:
    """去掉关键词首尾无意义的助词。"""
    text = question
    for particle in PARTICLES:
        text = text.replace(particle, "")
    return text.strip()


def _detail(item: Item) -> str:
    """一条记录的属性摘要，例如「处理中，客户 A 交付，10-21 到期」。"""
    status = ITEM_STATUS_LABELS.get(item.status, item.status)
    parts = [status]
    if item.project:
        parts.append(item.project.name)
    if item.assignee:
        parts.append(item.assignee.display_name)
    if item.due_date:
        parts.append(f"{item.due_date} 到期")
    return "，".join(parts)


def _rule_answer(
    parsed: ParsedQuery,
    items: list[Item],
    total: int,
    documents: list[DocumentHitData],
) -> str:
    """无法调用模型时按规则生成可解释答案。"""
    if total == 0 and not documents:
        scope = "、".join(parsed.conditions) or "全部记录"
        return f"按「{scope}」没有查到匹配的记录或资料。"

    parts: list[str] = []
    if total:
        status_counts: dict[str, int] = {}
        for item in items:
            label = ITEM_STATUS_LABELS.get(item.status, item.status)
            status_counts[label] = status_counts.get(label, 0) + 1
        breakdown = "、".join(f"{label} {count} 条" for label, count in status_counts.items())
        parts.append(f"查到 {total} 条记录，其中 {breakdown}。")

    if documents:
        parts.append(f"资料库命中 {len(documents)} 份资料，具体片段见下方原文线索。")

    return "\n\n".join(parts)


def _wants_documents(question: str, parsed: ParsedQuery) -> bool:
    """只有问题明确指向资料，或退化成关键词检索时才查资料全文。

    时间、人员、状态这类结构化筛选回答的是记录问题，拿整句话去做语义召回
    会把无关资料塞进结果，反而削弱结论的可信度。
    """
    if any(keyword in question for keyword in DOCUMENT_INTENT_KEYWORDS):
        return True
    return not parsed.conditions or parsed.filters.keyword is not None


def _document_queries(question: str) -> list[str]:
    """从整句问题里拆出可用于资料检索的词组。

    资料检索是词面/语义匹配，整句包含"找""里的"这类问法时，
    LIKE 和向量都很难命中；先去掉问句外壳，再逐个词组召回。
    """
    text = _strip_particles(question)
    text = re.sub(r"^(找|搜|搜索|查|检索)(一下)?", "", text)
    text = re.sub(r"^(资料库|资料|文档|文件|原文|附件)(里|中)?", "", text)
    for separator in DOCUMENT_QUERY_SEPARATORS:
        text = text.replace(separator, " ")

    terms: list[str] = []
    for term in text.split():
        term = re.sub(r"(要求|内容)$", "", term.strip())
        if len(term) >= 2 and term not in DOCUMENT_QUERY_NOISE:
            terms.append(term)

    fallback = _strip_particles(question)
    return terms[:4] or ([fallback] if fallback else [])


def _search_library(
    db: Session,
    question: str,
    *,
    limit: int,
    data_scope: DataScope | None,
    project_id: int | None,
    include_history: bool,
) -> list[DocumentHitData]:
    """按拆出的词组召回资料，并按资料 + 版本去重合并。"""
    merged: dict[tuple[int, int], DocumentHitData] = {}
    for term in _document_queries(question):
        for hit in search_documents(
            db,
            term,
            limit=limit,
            data_scope=data_scope,
            project_id=project_id,
            include_history=include_history,
        ):
            key = (hit.document.id, hit.version.id)
            existing = merged.get(key)
            if existing is None:
                merged[key] = hit
                continue
            existing.duplicate_count = max(existing.duplicate_count, hit.duplicate_count)
            if hit.score > existing.score:
                merged[key] = hit
    return sorted(merged.values(), key=lambda hit: hit.score, reverse=True)[:limit]


def _locator_text(locator: dict | None) -> str:
    """生成用于定位证据的简短文本。"""
    if not locator:
        return ""
    if locator.get("page"):
        return f"第 {locator['page']} 页"
    if locator.get("sheet"):
        row_from = locator.get("row_from")
        row_to = locator.get("row_to")
        if row_from and row_to:
            return f"{locator['sheet']} 第 {row_from}-{row_to} 行"
        return str(locator["sheet"])
    if locator.get("section"):
        return f"章节：{locator['section']}"
    return ""


def answer_question(
    db: Session,
    question: str,
    limit: int = 10,
    use_llm: bool = True,
    include_history: bool = False,
    data_scope: DataScope | None = None,
    user_id: int | None = None,
) -> dict:
    """按解析条件检索记录并生成回答。"""
    parsed = parse_question(db, question, data_scope)
    items, total = list_items(
        db,
        parsed.filters,
        page=1,
        page_size=limit,
        data_scope=data_scope,
    )
    documents = (
        _search_library(
            db,
            question,
            limit=min(limit, 10),
            data_scope=data_scope,
            project_id=parsed.filters.project_id,
            include_history=include_history,
        )
        if _wants_documents(question, parsed)
        else []
    )

    source = "rule"
    text = _rule_answer(parsed, items, total, documents)
    conditions = [*parsed.conditions]
    if include_history:
        conditions.append("资料检索包含历史版本")

    if use_llm and is_llm_available(db) and (items or documents):
        record_context = "\n".join(f"{item.code} | {item.title} | {_detail(item)}" for item in items)
        document_context = "\n".join(
            f"{hit.document.title} | V{hit.version.version_no} | "
            f"{_locator_text(hit.locator) or '未定位'} | {hit.snippet or ''}"
            for hit in documents
        )
        context = truncate(
            f"【记录】\n{record_context or '无'}\n\n【资料】\n{document_context or '无'}",
            60_000,
        )
        prompt = (
            f"用户的问题：{question}\n"
            f"系统解析出的筛选条件：{'、'.join(conditions) or '无'}\n"
            f"命中 {total} 条记录、{len(documents)} 份资料。以下是可引用的上下文：\n{context}"
        )
        reply = chat(
            ASK_SYSTEM_PROMPT,
            prompt,
            db=db,
            scene="ai.ask",
            user_id=user_id,
        )
        if reply:
            text = reply.strip()
            source = "llm"

    return {
        "question": question,
        "answer": text,
        "source": source,
        "conditions": conditions,
        "total": total,
        "items": items,
        "documents": documents,
        "document_total": len(documents),
        "query": _as_query(parsed.filters),
    }


def _as_query(filters: ItemFilters) -> dict:
    """转成可直接拼进 /items? 的参数，前端用来"看这批结果"。"""
    query: dict[str, object] = {}
    if filters.keyword:
        query["keyword"] = filters.keyword
    if filters.project_id is not None:
        query["project_id"] = filters.project_id
    if filters.type:
        query["type"] = filters.type
    if filters.status:
        query["status"] = filters.status
    if filters.assignee_id is not None:
        query["assignee_id"] = filters.assignee_id
    if filters.overdue_only:
        query["overdue_only"] = 1
    if filters.stale_only:
        query["stale_only"] = 1
    if filters.due_after is not None:
        query["due_after"] = filters.due_after.isoformat()
    if filters.due_before is not None:
        query["due_before"] = filters.due_before.isoformat()
    if filters.created_after is not None:
        query["created_after"] = to_local_date(filters.created_after).isoformat()
    if filters.created_before is not None:
        query["created_before"] = to_local_date(filters.created_before).isoformat()
    return query
