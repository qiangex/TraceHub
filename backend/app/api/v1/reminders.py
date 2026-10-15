"""提醒接口。"""

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.schemas.item import ItemBrief
from app.schemas.reminder import ReminderListOut, ReminderOut, ReminderSummary
from app.services import reminder_service
from app.services.item_service import STALE_DAYS_DEFAULT

router = APIRouter(prefix="/reminders", tags=["提醒"])

Scope = Literal["mine", "all"]


@router.get("", response_model=ReminderListOut, summary="待处理提醒")
def list_reminders(
    db: DbSession,
    user: CurrentUser,
    scope: Annotated[Scope, Query(description="mine = 只看我负责的，all = 全部")] = "mine",
    horizon_days: Annotated[int, Query(ge=1, le=30, description="多少天内到期算即将到期")] = 3,
    stale_days: Annotated[int, Query(ge=1, le=365, description="多少天没更新算停滞")] = STALE_DAYS_DEFAULT,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ReminderListOut:
    result = reminder_service.collect(
        db,
        user_id=user.id if scope == "mine" else None,
        horizon_days=horizon_days,
        stale_days=stale_days,
        limit=limit,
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
