"""提醒接口。"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access
from app.models import User
from app.schemas.ledger.item import ItemBrief
from app.schemas.ledger.reminder import ReminderListOut, ReminderOut, ReminderSummary
from app.services.ledger import reminder as reminder_service
from app.services.ledger.item import STALE_DAYS_DEFAULT

router = APIRouter(prefix="/ledger/reminders", tags=["提醒"])

REMINDER_MENUS = (
    "inbox",
    "ledger_items",
    "search",
    "ledger_board",
    "summary_worklogs",
)

Scope = Literal["mine", "all"]


@router.get("", response_model=ReminderListOut, summary="待处理提醒")
def list_reminders(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*REMINDER_MENUS))],
    scope: Annotated[Scope, Query(description="mine = 只看我负责的，all = 全部")] = "mine",
    horizon_days: Annotated[int, Query(ge=1, le=30, description="多少天内到期算即将到期")] = 3,
    stale_days: Annotated[int, Query(ge=1, le=365, description="多少天没更新算停滞")] = STALE_DAYS_DEFAULT,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    kind: Annotated[Literal["overdue", "due_today", "due_soon", "stale"] | None, Query()] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ReminderListOut:
    """待处理提醒。"""
    result = reminder_service.collect_reminders(
        db,
        user_id=user.id if scope == "mine" else None,
        horizon_days=horizon_days,
        stale_days=stale_days,
        limit=limit,
        data_scope=resolve_data_scope(db, user),
        kind=kind,
        offset=offset,
    )
    return ReminderListOut(
        summary=ReminderSummary(**result["summary"]),
        items=[
            ReminderOut(
                kind=entry["kind"],
                level=entry["level"],
                title=entry["title"],
                detail=entry["detail"],
                item=ItemBrief.model_validate(entry["item"]),
            )
            for entry in result["items"]
        ],
    )
