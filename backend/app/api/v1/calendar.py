"""日历订阅。"""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.data_scope import apply_item_scope, resolve_data_scope
from app.core.deps import DbSession, require_menu_access, verify_calendar_token
from app.core.permissions import has_any_menu_access
from app.core.security import create_calendar_feed_token
from app.core.time import local_today
from app.models import Item, User
from app.models.enums import CLOSED_STATUSES
from app.schemas.calendar import CalendarStatus
from app.services import ics_service

router = APIRouter(prefix="/calendar", tags=["日历订阅"])

FeedUser = Annotated[User, Depends(verify_calendar_token)]


@router.get("/status", response_model=CalendarStatus, summary="日历订阅状态")
def calendar_status(
    user: Annotated[User, Depends(require_menu_access("records_ledger"))],
) -> CalendarStatus:
    """返回当前用户专属的只读订阅地址。"""
    if not settings.calendar_token:
        return CalendarStatus(enabled=False)
    return CalendarStatus(
        enabled=True,
        url=f"{settings.api_prefix}/calendar/items.ics?token={create_calendar_feed_token(user.id)}",
    )


@router.get("/items.ics", summary="未闭环记录的到期日历")
def items_calendar(
    db: DbSession,
    user: FeedUser,
    horizon_days: Annotated[int, Query(ge=1, le=365, description="只看未来多少天内到期")] = 90,
    include_overdue: Annotated[bool, Query(description="包含已经超期的记录")] = True,
) -> Response:
    """给日历客户端订阅的 ICS 地址，只读、只包含未闭环的记录。

    令牌放在 URL 上（日历软件发不了自定义请求头）；令牌只代表一个用户，
    查询仍经过该用户当前角色的菜单与数据范围。
    """
    if not has_any_menu_access(db, user, ("records_ledger",)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该功能的菜单权限")

    today = local_today()
    stmt = apply_item_scope(
        select(Item).where(
            Item.deleted_at.is_(None),
            Item.status.not_in(list(CLOSED_STATUSES)),
            Item.due_date.is_not(None),
            Item.due_date <= today + timedelta(days=horizon_days),
        ),
        resolve_data_scope(db, user),
    ).options(
        selectinload(Item.project),
        selectinload(Item.assignee),
    ).order_by(
        Item.due_date,
        Item.id,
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
