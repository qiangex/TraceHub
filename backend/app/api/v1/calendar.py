"""日历订阅。"""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession, verify_calendar_token
from app.core.time import local_today
from app.models import Item
from app.models.enums import CLOSED_STATUSES
from app.schemas.calendar import CalendarStatus
from app.services import ics_service

router = APIRouter(prefix="/calendar", tags=["日历订阅"])

FeedGuard = Annotated[None, Depends(verify_calendar_token)]


@router.get("/status", response_model=CalendarStatus, summary="日历订阅状态")
def calendar_status(_: CurrentUser) -> CalendarStatus:
    """给网页端用：能订阅就返回地址，没配置就说明原因。

    地址里带的是**只读**的 CALENDAR_TOKEN；能登录的用户本来就能看到全部记录，
    所以把地址给已登录用户不额外扩大权限。未配置时返回 enabled=false，入口直接关掉。
    """
    if not settings.calendar_token:
        return CalendarStatus(enabled=False)
    return CalendarStatus(
        enabled=True,
        url=f"{settings.api_prefix}/calendar/items.ics?token={settings.calendar_token}",
    )


@router.get("/items.ics", summary="未闭环记录的到期日历")
def items_calendar(
    db: DbSession,
    _: FeedGuard,
    horizon_days: Annotated[int, Query(ge=1, le=365, description="只看未来多少天内到期")] = 90,
    include_overdue: Annotated[bool, Query(description="包含已经超期的记录")] = True,
) -> Response:
    """给日历客户端订阅的 ICS 地址，只读、只包含未闭环的记录。

    令牌放在 URL 上（日历软件发不了自定义请求头），所以这里刻意用一个只读的
    CALENDAR_TOKEN，而不是写入用的 INGEST_TOKEN。
    """
    today = local_today()
    stmt = (
        select(Item)
        .where(
            Item.deleted_at.is_(None),
            Item.status.not_in(list(CLOSED_STATUSES)),
            Item.due_date.is_not(None),
            Item.due_date <= today + timedelta(days=horizon_days),
        )
        .options(selectinload(Item.project), selectinload(Item.assignee))
        .order_by(Item.due_date, Item.id)
    )
    if not include_overdue:
        stmt = stmt.where(Item.due_date >= today)

    items = list(db.execute(stmt).scalars())
    payload = ics_service.build_calendar(items)
    return Response(
        content=payload,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'inline; filename="tracehub-items.ics"'},
    )
