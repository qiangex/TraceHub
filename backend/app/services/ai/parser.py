"""中文自然语言解析。

第一版用规则解析常见表达（时间、负责人、类型、优先级），
配置了可用模型后会优先调用大模型做结构化输出，失败自动回退规则。
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.core.time import local_today
from app.models.enums import ItemPriority, ItemType

logger = logging.getLogger(__name__)

MAX_RELATIVE_DAYS = 3650

ISSUE_KEYWORDS = (
    "问题",
    "异常",
    "报错",
    "错误",
    "失败",
    "崩溃",
    "卡住",
    "不好用",
    "打不开",
    "修复",
    "整改",
    "缺陷",
    "bug",
    "Bug",
    "BUG",
    "兼容",
    "闪退",
    "丢失",
    "不一致",
    "白屏",
    "乱码",
    "卡顿",
    "无响应",
    "无法",
    "缺少",
    "缺失",
    "对不上",
    "不准",
    "失效",
    "无效",
    "超时",
    "越权",
    "泄漏",
    "泄露",
    "错乱",
)
REQUIREMENT_KEYWORDS = (
    "需求",
    "新增",
    "增加",
    "支持",
    "希望能",
    "希望可以",
    "建议做",
    "要加",
    "需要做",
    "做一个",
    "加一个",
    "实现",
    "开发",
    "优化",
    "改版",
    "升级",
)
FOLLOWUP_KEYWORDS = ("跟进", "再确认", "待确认", "回头", "后续", "再看看", "评估一下")

HIGH_PRIORITY_KEYWORDS = ("紧急", "尽快", "马上", "立刻", "严重", "高优先", "最高优先", "很急")
LOW_PRIORITY_KEYWORDS = ("不急", "低优先", "有空", "慢慢", "方便时", "不着急")

# 按优先级排列：命中数相同时，前面的分组胜出（出问题不该被当成"想要什么"记下来）
TYPE_KEYWORD_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (ItemType.ISSUE, ISSUE_KEYWORDS),
    (ItemType.REQUIREMENT, REQUIREMENT_KEYWORDS),
    (ItemType.FOLLOWUP, FOLLOWUP_KEYWORDS),
)

WEEKDAY_MAP = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
WEEKDAY_DIGIT_MAP = {"1": 0, "2": 1, "3": 2, "4": 3, "5": 4, "6": 5, "7": 6}


@dataclass
class ParseResult:
    """解析产物。字段与 ItemCreate 对齐，方便直接入库。"""

    type: str
    title: str
    description: str | None = None
    due_date: date | None = None
    priority: str = ItemPriority.MEDIUM
    assignee_name: str | None = None
    project_name: str | None = None
    tag_names: list[str] = field(default_factory=list)
    matched: list[str] = field(default_factory=list)
    confidence: float = 0.3
    source: str = "rule"


def parse_due_date(text: str, today: date | None = None) -> date | None:
    """从中文表述中解析截止日期。识别不出的表达一律返回 None。"""
    today = today or local_today()
    week_start = today - timedelta(days=today.weekday())

    if match := re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?", text):
        year, month, day = (int(group) for group in match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    if match := re.search(r"(\d{1,2})月(\d{1,2})日?", text):
        month, day = int(match.group(1)), int(match.group(2))
        try:
            candidate = date(today.year, month, day)
        except ValueError:
            return None
        try:
            return candidate if candidate >= today else candidate.replace(year=today.year + 1)
        except ValueError:
            return None

    if match := re.search(r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)", text):
        month, day = int(match.group(1)), int(match.group(2))
        try:
            candidate = date(today.year, month, day)
        except ValueError:
            return None
        try:
            return candidate if candidate >= today else candidate.replace(year=today.year + 1)
        except ValueError:
            return None

    # 「下周五」必须早于「周五」判断，否则会被后者截走
    if match := re.search(r"(下下|下|本|这)?(?:周|星期)([一二三四五六日天1-7])", text):
        prefix, token = match.group(1), match.group(2)
        offset = WEEKDAY_MAP.get(token, WEEKDAY_DIGIT_MAP.get(token))
        if offset is None:
            return None
        if prefix == "下下":
            base = week_start + timedelta(days=14)
        elif prefix == "下":
            base = week_start + timedelta(days=7)
        else:
            base = week_start
        target = base + timedelta(days=offset)
        if prefix in (None, "本", "这") and target < today:
            target += timedelta(days=7)
        return target

    if re.search(r"(本周|这周)(内|之前|前)?", text):
        return week_start + timedelta(days=6)
    if re.search(r"(下周|下个?星期)(内|之前|前)?", text):
        return week_start + timedelta(days=13)
    if re.search(r"(月底|月末|这个月底)(前|之前)?", text):
        try:
            next_month = today.replace(day=28) + timedelta(days=4)
            return next_month - timedelta(days=next_month.day)
        except OverflowError:
            return None
    if re.search(r"(下个月|下月)(初|初前)", text):
        try:
            return (today.replace(day=28) + timedelta(days=4)).replace(day=1)
        except OverflowError:
            return None

    if "大后天" in text:
        return today + timedelta(days=3)
    if "后天" in text:
        return today + timedelta(days=2)
    if "明天" in text or "明日" in text:
        return today + timedelta(days=1)
    if "今天" in text or "今日" in text:
        return today

    if match := re.search(r"(\d+)\s*(天|日)(内|后|之后|以后|以内)", text):
        return _add_days(today, int(match.group(1)))
    if match := re.search(r"(\d+)\s*(周|星期)(内|后|之后|以后|以内)", text):
        return _add_days(today, 7 * int(match.group(1)))
    if match := re.search(r"(\d+)\s*个?月(内|后|之后|以后|以内)", text):
        return _add_days(today, 30 * int(match.group(1)))

    return None

def _add_days(today: date, days: int) -> date | None:
    """按业务上限计算相对日期；超限或溢出时视为无法识别。"""
    if days < 0 or days > MAX_RELATIVE_DAYS:
        return None
    try:
        return today + timedelta(days=days)
    except OverflowError:
        return None


def _detect_type(text: str) -> tuple[str, bool]:
    """按命中关键词数量判定类型。

    一句话里常同时出现两类词（"官网改版：登录页白屏"，改版是需求词、白屏是问题词），
    取命中多的一方；两边一样多时按 TYPE_KEYWORD_GROUPS 的顺序，问题优先。
    """
    best_type: str | None = None
    best_score = 0
    for item_type, keywords in TYPE_KEYWORD_GROUPS:
        score = sum(1 for keyword in keywords if keyword in text)
        if score > best_score:
            best_type, best_score = item_type, score
    if best_type is None:
        # 没有明确信号时归入「待跟进」：它的定位就是"还没定论，先记下来别忘了"
        return ItemType.FOLLOWUP, False
    return best_type, True


def _detect_priority(text: str) -> tuple[str, bool]:
    """从文本语气和关键词推断优先级。"""
    if any(keyword in text for keyword in HIGH_PRIORITY_KEYWORDS):
        return ItemPriority.HIGH, True
    if any(keyword in text for keyword in LOW_PRIORITY_KEYWORDS):
        return ItemPriority.LOW, True
    return ItemPriority.MEDIUM, False


def _match_longest(text: str, names: list[str]) -> str | None:
    """匹配出现的最长候选名，避免"项目A"误匹配到"项目A2"。"""
    for name in sorted({name for name in names if name}, key=len, reverse=True):
        if name in text:
            return name
    return None


def _match_assignee(text: str, users: list[str]) -> str | None:
    """从文本中匹配负责人姓名。"""
    for name in sorted({name for name in users if name}, key=len, reverse=True):
        if re.search(rf"(给|由|让|找|请)\s*{re.escape(name)}", text):
            return name
        if re.search(rf"@{re.escape(name)}", text):
            return name
        if re.search(rf"{re.escape(name)}\s*(负责|跟进|处理|支持|确认)", text):
            return name
    return None


def _make_title(text: str, project_name: str | None = None) -> str:
    """生成去掉客套和项目名的简短标题。"""
    cleaned = re.sub(r"\s+", " ", text).strip()
    # 口语前缀可能连续出现（"麻烦帮忙看一下"），因此整组允许重复
    cleaned = re.sub(
        r"^(?:(?:麻烦|帮忙|请帮忙|请|记得|备注|补充|说明)\s*[，,：:]?\s*)+",
        "",
        cleaned,
    )
    # 项目名常被写在句首（"官网改版：登录页白屏"），它已经有独立字段，标题里去掉避免重复
    if project_name:
        without_project = re.sub(rf"^{re.escape(project_name)}\s*[，,：:、\-—．.]?\s*", "", cleaned)
        if without_project.strip():
            cleaned = without_project
    head = re.split(r"[。！？!?\n]", cleaned, maxsplit=1)[0].strip()
    head = re.sub(r"^@[^\s]+\s*", "", head)
    if len(head) > 60:
        head = head[:57] + "…"
    return head or cleaned[:60] or "未命名记录"


def parse_text(
    text: str,
    *,
    projects: list[str] | None = None,
    users: list[str] | None = None,
    tags: list[str] | None = None,
    today: date | None = None,
) -> ParseResult:
    """规则解析。projects/users/tags 为系统里已有的名称列表。"""
    text = (text or "").strip()
    matched: list[str] = []

    item_type, type_hit = _detect_type(text)
    if type_hit:
        matched.append("type")

    priority, priority_hit = _detect_priority(text)
    if priority_hit:
        matched.append("priority")

    due = parse_due_date(text, today)
    if due:
        matched.append("due_date")

    project_name = _match_longest(text, projects or [])
    if project_name:
        matched.append("project")

    assignee_name = _match_assignee(text, users or [])
    if assignee_name:
        matched.append("assignee")

    tag_names = [tag for tag in (tags or []) if tag and tag in text]
    if tag_names:
        matched.append("tags")

    # 规则解析不该声称高置信度，命中信号越多越可信，封顶 0.9
    confidence = min(0.9, 0.25 + 0.15 * len(matched))

    return ParseResult(
        type=item_type,
        title=_make_title(text, project_name),
        description=text if len(text) > 60 else None,
        due_date=due,
        priority=priority,
        assignee_name=assignee_name,
        project_name=project_name,
        tag_names=tag_names,
        matched=matched,
        confidence=round(confidence, 2),
        source="rule",
    )


SYSTEM_PROMPT = """你是项目台账的录入助手。把用户的一句话转成 JSON，字段如下：
- title: 简洁标题，不超过 40 字，去掉"麻烦""帮忙"这类口语前缀
- type: requirement(需求) | issue(整改问题) | followup(待跟进)
- description: 整理后的记录正文，保留输入里的关键事实、条件和细节；去掉口语前缀，不要只复述标题，也不要编造
- priority: high | medium | low
- due_date: YYYY-MM-DD，没有明确时间则 null
- assignee_name: 负责人姓名，没有则 null
- project_name: 项目名，没有则 null
- tags: 字符串数组，可为空
只输出 JSON，不要解释。"""


def parse_with_llm(
    text: str,
    context: dict,
    *,
    db=None,
    user_id: int | None = None,
    scene: str = "ai.parse",
) -> ParseResult | None:
    """调用大模型解析；失败返回 None，由调用方回退规则解析。"""
    from app.services.ai.chat import chat_json
    from app.services.ai.prompt import join_names, truncate

    user_prompt = (
        f"今天的日期是 {local_today().isoformat()}。\n"
        f"已有项目：{join_names(context.get('projects')) or '无'}\n"
        f"已有成员：{join_names(context.get('users')) or '无'}\n"
        f"已有标签：{join_names(context.get('tags')) or '无'}\n\n"
        f"用户输入：{truncate(text, 2000)}"
    )
    data = chat_json(
        SYSTEM_PROMPT,
        user_prompt,
        db=db,
        scene=scene,
        user_id=user_id,
    )
    if not data:
        return None

    try:
        raw_due = data.get("due_date")
        due = date.fromisoformat(raw_due) if isinstance(raw_due, str) and raw_due else None
    except ValueError:
        due = None

    def _pick(value, allowed: list[str], default: str) -> str:
        """选择第一个命中的候选词。"""
        return value if value in allowed else default

    return ParseResult(
        type=_pick(data.get("type"), [str(item) for item in ItemType], ItemType.FOLLOWUP),
        title=(data.get("title") or _make_title(text))[:255],
        description=data.get("description") or None,
        due_date=due,
        priority=_pick(data.get("priority"), [str(item) for item in ItemPriority], ItemPriority.MEDIUM),
        assignee_name=data.get("assignee_name") or None,
        project_name=data.get("project_name") or None,
        tag_names=[str(item) for item in (data.get("tags") or [])],
        matched=["llm"],
        confidence=0.85,
        source="llm",
    )


def build_item_draft(
    text: str,
    context: dict,
    use_llm: bool = True,
    *,
    db=None,
    user_id: int | None = None,
    scene: str = "ai.parse",
) -> ParseResult:
    """优先大模型，失败回退规则解析。"""
    from app.services.ai.chat import is_llm_available

    llm_failed = False
    if use_llm and is_llm_available(db):
        try:
            if result := parse_with_llm(text, context, db=db, user_id=user_id, scene=scene):
                return result
            # 调用了模型但没拿到可用结果，也算失败，让用户能感知到这次是用规则兜底
            llm_failed = True
        except Exception:
            logger.warning("大模型解析失败，回退规则解析", exc_info=True)
            llm_failed = True

    result = parse_text(
        text,
        projects=context.get("projects") or [],
        users=context.get("users") or [],
        tags=context.get("tags") or [],
    )
    if llm_failed:
        result.source = "rule_llm_failed"
    return result
