"""运维档案变更流水写入。"""

from collections.abc import Iterable
from datetime import UTC, date, datetime, time
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope
from app.models import OpsChangeLog, OpsUnit, User


def add_action_log(
    db: Session,
    unit: OpsUnit,
    actor: User,
    *,
    entity_type: str,
    entity_id: int,
    entity_label: str,
    action: str,
    label: str,
) -> OpsChangeLog:
    """写入一次动作事件，例如锁定、删除申请、恢复。"""
    log = OpsChangeLog(
        unit_id=unit.id,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_label=entity_label,
        change_group_id=uuid4().hex,
        action=action,
        label=label,
        actor_id=actor.id,
        actor_name=_actor_name(actor),
    )
    db.add(log)
    return log


def add_field_changes(
    db: Session,
    unit: OpsUnit,
    actor: User,
    *,
    entity_type: str,
    entity_id: int,
    entity_label: str,
    changes: Iterable[tuple[str, str, object, object, bool]],
) -> int:
    """把同一次保存的字段变化写成一组变更记录，返回实际写入条数。"""
    group_id = uuid4().hex
    count = 0
    for field, label, before, after, is_secret in changes:
        if before == after and not is_secret:
            continue
        log = OpsChangeLog(
            unit_id=unit.id,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_label=entity_label,
            change_group_id=group_id,
            action="update",
            field=field,
            label=label,
            old_value=None if is_secret else _display_value(before),
            new_value=_secret_change_text(after) if is_secret else _display_value(after),
            is_secret=is_secret,
            actor_id=actor.id,
            actor_name=_actor_name(actor),
        )
        db.add(log)
        count += 1
    return count


def list_changes(
    db: Session,
    unit_id: int,
    data_scope: DataScope | None,
    *,
    entity_type: str | None = None,
    actor_id: int | None = None,
    occurred_after: date | datetime | None = None,
    occurred_before: date | datetime | None = None,
    limit: int = 500,
) -> list[OpsChangeLog]:
    """查询单位变更时间线。"""
    from app.services.ops.unit.query import get_unit

    get_unit(db, unit_id, data_scope, include_deleted=True)
    stmt = (
        select(OpsChangeLog)
        .where(OpsChangeLog.unit_id == unit_id)
        .order_by(OpsChangeLog.occurred_at.desc(), OpsChangeLog.id.desc())
        .limit(limit)
    )
    if entity_type:
        stmt = stmt.where(OpsChangeLog.entity_type == entity_type)
    if actor_id is not None:
        stmt = stmt.where(OpsChangeLog.actor_id == actor_id)
    if occurred_after is not None:
        stmt = stmt.where(OpsChangeLog.occurred_at >= _as_utc_naive(occurred_after))
    if occurred_before is not None:
        stmt = stmt.where(OpsChangeLog.occurred_at <= _as_utc_naive(occurred_before))
    return list(db.execute(stmt).scalars())


def _actor_name(actor: User) -> str:
    """保存操作人姓名快照，避免用户改名后历史不可读。"""
    return actor.display_name or actor.username


def _as_utc_naive(value: date | datetime) -> datetime:
    """日期按 UTC 起止处理；带时区时间统一转成库内使用的 UTC 无时区值。"""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value
        return value.astimezone(UTC).replace(tzinfo=None)
    return datetime.combine(value, time.min)


def _display_value(value: object) -> str | None:
    """把字段值转成可读文本。"""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return "是" if value else "否"
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value)


def _secret_change_text(value: object) -> str:
    """敏感字段只记录动作，不落任何明文或旧密文。"""
    return "密码已清空" if str(value) == "已清空" else "密码已修改"
