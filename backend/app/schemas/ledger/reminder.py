"""提醒模型。

提醒不是通知系统，只是"把该看的记录按紧要程度挑出来"。所以这里没有已读/未读状态，
也不需要推送渠道——前端每次打开拉一次就够了。
"""

from pydantic import BaseModel, Field

from app.schemas.ledger.item import ItemBrief


class ReminderOut(BaseModel):
    """提醒出参。"""
    kind: str = Field(description="overdue / due_today / due_soon / stale")
    level: str = Field(description="danger / warning / info")
    title: str
    detail: str
    item: ItemBrief


class ReminderSummary(BaseModel):
    """提醒汇总。"""
    total: int = 0
    overdue: int = 0
    due_today: int = 0
    due_soon: int = 0
    stale: int = 0


class ReminderListOut(BaseModel):
    """提醒列表出参。"""
    summary: ReminderSummary
    items: list[ReminderOut]
