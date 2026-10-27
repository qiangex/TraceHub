"""外部系统接入：IM 机器人、邮件、代码仓库、外部工单。

外部系统用共享令牌鉴权（请求头 X-TraceHub-Token），不占用成员账号。
"""

import logging
import re
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import DataScope
from app.core.deps import DbSession, verify_ingest_token
from app.models import Item, LogKind, User
from app.models.enums import ITEM_STATUS_LABELS
from app.schemas.code_repository import (
    SvnRevisionIn,
    SvnRevisionResult,
    SvnSyncFailureIn,
    SvnSyncFailureResult,
)
from app.schemas.integration import TicketEventIn, TicketEventResult
from app.schemas.item import ItemCreate, ItemUpdate
from app.services import code_repository_service, item_service, ticket_sync
from app.services.ai import ingest
from app.services.item_refs import collect_referenced_items

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations", tags=["外部接入"])

IngestGuard = Annotated[None, Depends(verify_ingest_token)]
SYSTEM_SCOPE = DataScope(unrestricted=True)


def _system_actor(db: Session) -> User:
    """外部写入需要一个审计归属账号，不使用固定角色或固定账号。"""
    stmt = select(User).where(User.is_active.is_(True))
    if settings.integration_actor_username:
        stmt = stmt.where(User.username == settings.integration_actor_username)
    actor = db.execute(stmt.order_by(User.id)).scalars().first()
    if actor is None:
        raise HTTPException(status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR, detail="系统内没有可用的启用账号")
    return actor


@router.post("/im/{channel}/webhook", response_model=dict, summary="IM 机器人消息接入")
def im_webhook(
    channel: str,
    db: DbSession,
    _: IngestGuard,
    payload: Annotated[dict[str, Any], Body()],
) -> dict:
    """接收群消息并生成记录。

    不同 IM 的消息结构差异很大，这里只约定最小字段：
    text（必填）、sender、project_id。复杂结构由各渠道适配器转换后再调用。
    """
    text = (payload.get("text") or payload.get("content") or "").strip()
    if not text:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="缺少 text 字段")

    source = payload.get("sender") or f"{channel} 机器人"
    return _ingest_message(db, text, source=f"{channel}:{source}", project_id=payload.get("project_id"))


@router.post("/email/webhook", response_model=dict, summary="邮件转记录")
def email_webhook(
    db: DbSession,
    _: IngestGuard,
    payload: Annotated[dict[str, Any], Body()],
) -> dict:
    """接收"收件箱解析"服务的报文，把邮件正文变成一条记录。

    邮件服务（Mailgun / SendGrid / 自建转发）的字段名各不相同，这里只约定最小的三个：
    subject、from、text（或 body/plain）。主题并进正文一起解析，
    因为甲方往往把"哪个项目、要做什么"写在主题里。
    """
    subject = str(payload.get("subject") or "").strip()
    body = str(payload.get("text") or payload.get("body") or payload.get("plain") or "").strip()
    text = "\n".join(part for part in (subject, body) if part)
    if not text:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="邮件没有可解析的主题或正文")

    sender = str(payload.get("from") or payload.get("sender") or "邮件").strip()
    return _ingest_message(db, text, source=f"email:{sender}", project_id=payload.get("project_id"))


def _ingest_message(db: Session, text: str, *, source: str, project_id: int | None) -> dict:
    """IM / 邮件 / 脚本消息的公共落库路径：解析成草稿后直接建记录。"""
    actor = _system_actor(db)
    draft, item = ingest.ingest_text(
        db,
        text,
        actor,
        project_id=project_id,
        use_llm=True,
        source=source,
        auto_create=True,
        data_scope=SYSTEM_SCOPE,
    )
    assert item is not None
    return {
        "code": item.code,
        "id": item.id,
        "type": item.type,
        "title": item.title,
        "confidence": draft.confidence,
        "source": draft.source,
    }


@router.post("/svn/revisions", response_model=SvnRevisionResult, summary="SVN 提交接入")
def svn_revision(
    db: DbSession,
    _: IngestGuard,
    payload: Annotated[SvnRevisionIn, Body()],
) -> SvnRevisionResult:
    """接收 post-commit 钩子上报的 revision，按仓库 + revision 幂等写入。"""
    actor = _system_actor(db)
    commit, linked, duplicate = code_repository_service.ingest_revision(db, payload, actor)
    return SvnRevisionResult(
        repository_id=commit.repository_id,
        repository_key=commit.repository.repository_key,
        revision=commit.revision,
        commit_id=commit.id,
        duplicate=duplicate,
        linked=[item.code for item in linked],
    )


@router.post("/svn/sync-failures", response_model=SvnSyncFailureResult, summary="SVN 上报失败回执")
def svn_sync_failure(
    db: DbSession,
    _: IngestGuard,
    payload: Annotated[SvnSyncFailureIn, Body()],
) -> SvnSyncFailureResult:
    """钩子在 SVN 服务器侧失败时的回执。

    钩子的失败（svnlook 读不到、上报被拒、网络不通）只发生在 SVN 服务器上，
    不回传就永远不会出现在「同步状态」页里。仓库标识查不到时只记日志，不报错，
    避免钩子为了"报错"再失败一次。
    """
    repository = code_repository_service.record_sync_error(db, payload.repository_key, payload.message)
    if repository is None:
        logger.warning("SVN 上报失败回执找不到仓库标识：%s（%s）", payload.repository_key, payload.message)
    return SvnSyncFailureResult(recorded=repository is not None, repository_key=payload.repository_key)


@router.post("/git/webhook", response_model=dict, summary="代码仓库事件接入")
def git_webhook(
    db: DbSession,
    _: IngestGuard,
    payload: Annotated[dict[str, Any], Body()],
) -> dict:
    """解析提交信息里的 TH-123 引用，回写到对应记录的跟进时间线。"""
    actor = _system_actor(db)
    commits = payload.get("commits") or ([payload] if payload.get("message") else [])
    if not commits:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="没有可处理的提交")

    linked: list[dict] = []
    for commit in commits:
        message = str(commit.get("message") or "")
        author = commit.get("author") or commit.get("author_name") or "未知"
        sha = str(commit.get("id") or commit.get("sha") or "")[:8]
        for item in collect_referenced_items(db, message):
            summary = message.splitlines()[0][:200]
            item_service.add_log(
                db,
                item,
                f"代码提交 {sha}（{author}）：{summary}",
                actor,
                kind="external",
            )
            linked.append({"code": item.code, "commit": sha})

    logger.info("代码事件回写完成，命中 %d 条记录", len(linked))
    return {"linked": linked, "count": len(linked)}


@router.post("/items", response_model=dict, summary="通用记录写入（供脚本与自动化使用）")
def create_from_external(
    db: DbSession,
    _: IngestGuard,
    payload: Annotated[ItemCreate, Body()],
) -> dict:
    actor = _system_actor(db)
    item = item_service.create_item(db, payload, actor, data_scope=SYSTEM_SCOPE)
    return {"code": item.code, "id": item.id, "title": item.title}


@router.post("/tickets/webhook", response_model=TicketEventResult, summary="外部工单事件接入")
def ticket_webhook(db: DbSession, _: IngestGuard, payload: TicketEventIn) -> TicketEventResult:
    """外部工单系统（Jira / 禅道 / 自研）推事件进来，对齐两边的编号和状态。

    定位顺序：先按外部编号找，再按本系统编号（`TH-12`）找。找到后：

    - 本系统这边还没记对方编号的，把编号绑上 —— 这就是"互相同步编号"；
    - 状态名能翻译成本系统状态的就一起改掉，认不出来只写时间线，不动状态；
    - 已经绑了别的编号时不静默改绑，直接回 409，换绑到界面上显式改。

    外部事件引起的状态变化不再反向推出去，避免两边互相触发。
    """
    actor = _system_actor(db)
    item = _locate_item(db, payload)
    if item is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="没找到对应记录：请提供已绑定的 external_ref，或用 code 指明本系统编号",
        )

    ref = payload.ref
    linked = False
    if ref and not item.external_ref:
        item = item_service.update_item(db, item, ItemUpdate(external_ref=ref), actor)
        linked = True
    elif ref and item.external_ref != ref:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"记录 {item.code} 已绑定 {item.external_ref}，不能自动改成 {ref}",
        )

    log_body = ticket_sync.describe_event(
        external_ref=item.external_ref or item.code,
        event=payload.event,
        status=payload.status,
        comment=payload.comment,
        assignee=payload.assignee,
        url=payload.url,
    )
    if payload.title:
        log_body = f"{log_body}；标题：{payload.title}"
    item_service.add_log(db, item, log_body, actor, kind=LogKind.EXTERNAL)

    mapped = ticket_sync.resolve_status(payload.status)
    status_changed = mapped is not None and mapped != item.status
    if status_changed:
        label = ITEM_STATUS_LABELS.get(mapped, str(mapped))
        item = item_service.change_status(
            db,
            item,
            str(mapped),
            actor,
            note=f"外部工单同步为「{label}」",
            notify_external=False,
        )

    logger.info("外部工单事件已处理：%s（绑定 %s）", item.code, linked)
    return TicketEventResult(
        code=item.code,
        id=item.id,
        external_ref=item.external_ref,
        status=item.status,
        linked=linked,
        status_changed=status_changed,
        log=log_body,
    )


def _locate_item(db: Session, payload: TicketEventIn) -> Item | None:
    """先按外部编号找，再按本系统编号找。"""
    ref = payload.ref
    if ref:
        item = (
            db.execute(select(Item).where(Item.external_ref == ref, Item.deleted_at.is_(None))).scalars().first()
        )
        if item is not None:
            return item

    if payload.code:
        matched = re.fullmatch(r"(?:TH-)?(\d+)", payload.code.strip(), re.IGNORECASE)
        if matched:
            item = db.get(Item, int(matched.group(1)))
            if item is not None and item.deleted_at is None:
                return item
    return None
