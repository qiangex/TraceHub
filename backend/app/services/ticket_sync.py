"""外部工单编号同步。

「和已有系统互相同步编号」这件事不绑定任何一家厂商，只约定两件事：

1. 外部编号统一存在 `Item.external_ref`，格式 `<系统>:<外部编号>`，
   例如 `jira:PROJ-128`、`zentao:3412`。编号本身由对方生成，本系统只负责记住它。
2. 出入两个方向都走最小报文：外部系统用 webhook 把事件推进来（见 integrations.py），
   本系统把状态变化推出去（配置 `TICKET_SYNC_URL` 后生效）。

各家的报文差异（Jira 的 `issue.key`、禅道的 `id`）由各自适配器转换后再调用这里，
所以对接一套新系统不需要改本模块，只需要加一个适配器。
"""

import logging
from datetime import UTC, datetime

import httpx
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Item, ItemStatus

logger = logging.getLogger(__name__)

MAX_REF_LENGTH = 128

# 外部状态名 → 本系统状态。各家叫法差异很大，所以按词表兜，不做"必填状态"的强约束。
_STATUS_GROUPS: dict[ItemStatus, tuple[str, ...]] = {
    ItemStatus.PENDING: ("pending", "todo", "to do", "open", "new", "active", "待处理", "新建", "激活", "未开始"),
    ItemStatus.IN_PROGRESS: ("in progress", "doing", "started", "processing", "进行中", "处理中", "已开始"),
    ItemStatus.DONE: ("done", "closed", "close", "resolved", "fixed", "completed", "已完成", "已解决", "已关闭"),
    ItemStatus.ON_HOLD: ("on hold", "blocked", "hold", "paused", "挂起", "暂停"),
    ItemStatus.WONT_DO: (
        "wont do",
        "wontfix",
        "won't fix",
        "rejected",
        "invalid",
        "duplicate",
        "不做",
        "不处理",
        "已拒绝",
        "重复",
    ),
}

STATUS_ALIASES: dict[str, ItemStatus] = {
    alias: status for status, aliases in _STATUS_GROUPS.items() for alias in aliases
}


def normalize_system(value: str) -> str:
    """系统标识统一转小写，避免 `Jira:` 和 `jira:` 变成两个系统。"""
    return value.strip().lower()


def build_ref(system: str, external_id: str) -> str:
    """拼出 external_ref。外部编号里的空白和冒号前面那段会被规整掉。"""
    return f"{normalize_system(system)}:{external_id.strip()}"


def parse_ref(ref: str) -> tuple[str, str] | None:
    """拆 external_ref，返回 (系统标识, 外部编号)。

    没带系统前缀（对方直接给 `PROJ-128`）时系统标识返回空串，
    仍然算有效编号——有些自研系统就是纯数字。
    """
    ref = ref.strip()
    if not ref or len(ref) > MAX_REF_LENGTH:
        return None
    system, separator, external_id = ref.partition(":")
    if not separator:
        return "", ref
    external_id = external_id.strip()
    if not external_id:
        return None
    return normalize_system(system), external_id


def resolve_status(raw: str | None) -> ItemStatus | None:
    """把外部状态名翻译成本系统状态；认不出来返回 None（只记时间线，不动状态）。"""
    if not raw:
        return None
    key = raw.strip().lower().replace("_", " ").replace("-", " ")
    key = " ".join(key.split())
    if key in STATUS_ALIASES:
        return STATUS_ALIASES[key]
    try:
        return ItemStatus(key)
    except ValueError:
        return None


def describe_event(
    *,
    external_ref: str,
    event: str | None = None,
    status: str | None = None,
    comment: str | None = None,
    assignee: str | None = None,
    url: str | None = None,
) -> str:
    """把外部事件转成一条人能读懂的时间线文案。"""
    headline = f"外部工单 {external_ref}"
    if event:
        headline = f"{headline} {event.strip()}"
    detail = []
    if status:
        detail.append(f"状态：{status.strip()}")
    if assignee:
        detail.append(f"处理人：{assignee.strip()}")
    if comment:
        detail.append(f"备注：{comment.strip()}")
    if url:
        detail.append(url.strip())
    if detail:
        return "；".join([headline, *detail])
    return headline


def notify(db: Session, item: Item, *, event: str) -> bool:
    """把一条记录的状态变化推给外部工单系统。

    没配 `TICKET_SYNC_URL`、或这条记录没绑定外部编号时，什么都不做——
    本地台账不依赖任何外部系统也能完整使用。推送是尽力而为的：失败只记日志，
    绝不影响本地写入。
    """
    url = settings.ticket_sync_url
    if not url or not item.external_ref:
        return False

    project = _load_relation(db, item, "project")
    assignee = _load_relation(db, item, "assignee")
    payload = {
        "event": event,
        "code": item.code,
        "id": item.id,
        "external_ref": item.external_ref,
        "title": item.title,
        "type": item.type,
        "status": item.status,
        "priority": item.priority,
        "due_date": item.due_date.isoformat() if item.due_date else None,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "project": project.name if project else None,
        "assignee": assignee.display_name if assignee else None,
        "occurred_at": datetime.now(tz=UTC).isoformat(),
    }
    headers = {"X-TraceHub-Token": settings.ticket_sync_token} if settings.ticket_sync_token else {}
    return _post_json(url, payload, headers)


def _load_relation(db: Session, item: Item, attribute: str) -> object | None:
    """按需补加载关系字段；补不出来就按空处理，推送不因为关系字段而失败。"""
    if attribute in inspect(item).unloaded:
        try:
            db.refresh(item, [attribute])
        except SQLAlchemyError:
            logger.debug("外部工单同步：补加载 %s 失败，按空处理", attribute)
            return None
    return getattr(item, attribute, None)


def _post_json(url: str, payload: dict, headers: dict[str, str]) -> bool:
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=settings.ticket_sync_timeout_seconds)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("外部工单同步推送失败：%s", exc)
        return False
    return True
