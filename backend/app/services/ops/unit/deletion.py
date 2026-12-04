"""锁定单位删除审批、回收站清理与删除凭证。"""

import logging
from datetime import datetime
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import false, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_ops_scope
from app.core.permissions import PERM_OPS_UNIT_DELETE_APPROVE, has_permission
from app.core.storage import get_storage
from app.db.base import utcnow
from app.models import OpsChangeLog, OpsDeleteRequest, OpsPurgeRecord, OpsUnit, User
from app.schemas.ops.delete_request import OpsDeleteRequestActionRequest, OpsDeleteRequestCreate
from app.services.ops.change_log import add_action_log
from app.services.ops.unit.command import move_unit_to_recycle
from app.services.ops.unit.query import get_unit

logger = logging.getLogger(__name__)

DELETE_NOTICE_STATUSES = ("approved", "rejected")


def create_delete_request(
    db: Session,
    unit: OpsUnit,
    payload: OpsDeleteRequestCreate,
    actor: User,
) -> OpsDeleteRequest:
    """为锁定单位提交删除申请。"""
    if unit.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="单位已移入回收站")
    if not unit.is_locked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未锁定单位可以直接删除")
    if unit.delete_requested_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该单位已有待审批删除申请")
    if unit.created_by_id != actor.id and not has_permission(db, actor, PERM_OPS_UNIT_DELETE_APPROVE):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有创建人可以提交删除申请")

    request = OpsDeleteRequest(
        unit_id=unit.id,
        requester_id=actor.id,
        requester_name=actor.display_name or actor.username,
        reason=payload.reason,
        status="pending",
        requested_at=utcnow(),
    )
    db.add(request)
    unit.delete_requested_at = request.requested_at
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="delete_request",
        label=f"提交删除申请：{payload.reason}",
    )
    db.commit()
    db.refresh(request)
    return request


def list_delete_requests(
    db: Session,
    data_scope: DataScope | None,
    page: int,
    page_size: int,
    *,
    requester_id: int | None = None,
    request_status: str | None = None,
    unit_id: int | None = None,
) -> tuple[list[OpsDeleteRequest], int]:
    """查询删除申请，按单位数据范围裁剪。"""
    base = (
        select(OpsDeleteRequest)
        .join(OpsUnit, OpsUnit.id == OpsDeleteRequest.unit_id)
    )
    base = apply_ops_scope(base, data_scope)
    if requester_id is not None:
        base = base.where(OpsDeleteRequest.requester_id == requester_id)
    if request_status:
        base = base.where(OpsDeleteRequest.status == request_status)
    if unit_id is not None:
        base = base.where(OpsDeleteRequest.unit_id == unit_id)

    total = db.execute(
        select(func.count()).select_from(base.order_by(None).subquery())
    ).scalar_one()
    rows = list(
        db.execute(
            base.order_by(OpsDeleteRequest.requested_at.desc(), OpsDeleteRequest.id.desc())
            .options(selectinload(OpsDeleteRequest.unit))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).unique().scalars()
    )
    return rows, total


def list_delete_request_notices(
    db: Session,
    requester_id: int,
    page: int,
    page_size: int,
) -> tuple[list[OpsDeleteRequest], int]:
    """查询申请人尚未查看的审批结果。"""
    base = select(OpsDeleteRequest).where(
        OpsDeleteRequest.requester_id == requester_id,
        OpsDeleteRequest.status.in_(DELETE_NOTICE_STATUSES),
        OpsDeleteRequest.requester_read_at.is_(None),
    )
    total = db.execute(
        select(func.count()).select_from(base.order_by(None).subquery())
    ).scalar_one()
    rows = list(
        db.execute(
            base.order_by(OpsDeleteRequest.reviewed_at.desc(), OpsDeleteRequest.id.desc())
            .options(selectinload(OpsDeleteRequest.unit))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars()
    )
    return rows, total


def mark_delete_notice_read(
    db: Session,
    request_id: int,
    requester_id: int,
) -> OpsDeleteRequest:
    """申请人查看审批结果后标记已读。"""
    request = db.execute(
        select(OpsDeleteRequest)
        .where(
            OpsDeleteRequest.id == request_id,
            OpsDeleteRequest.requester_id == requester_id,
            OpsDeleteRequest.status.in_(DELETE_NOTICE_STATUSES),
        )
        .options(selectinload(OpsDeleteRequest.unit))
    ).scalar_one_or_none()
    if request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="审批结果通知不存在")
    if request.requester_read_at is None:
        request.requester_read_at = utcnow()
        db.commit()
        db.refresh(request)
    return request


def approve_delete_request(
    db: Session,
    request_id: int,
    payload: OpsDeleteRequestActionRequest,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDeleteRequest:
    """审批通过后把单位移入回收站。"""
    request = _get_pending_request(db, request_id, data_scope)
    unit = get_unit(db, request.unit_id, data_scope, for_update=True)
    if unit.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="单位已移入回收站")

    now = utcnow()
    request.status = "approved"
    request.reviewer_id = actor.id
    request.reviewer_name = actor.display_name or actor.username
    request.reviewed_at = now
    request.review_note = payload.note
    request.requester_read_at = now if request.requester_id == actor.id else None
    request.is_self_approved = request.requester_id == actor.id
    move_unit_to_recycle(db, unit, actor)
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="delete_approve",
        label="管理员审批通过删除申请，单位移入回收站",
    )
    db.commit()
    db.refresh(request)
    return request


def reject_delete_request(
    db: Session,
    request_id: int,
    payload: OpsDeleteRequestActionRequest,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDeleteRequest:
    """驳回删除申请，恢复可编辑状态。"""
    request = _get_pending_request(db, request_id, data_scope)
    unit = get_unit(db, request.unit_id, data_scope, for_update=True)
    _resolve_request(db, request, unit, actor, "rejected", payload.note)
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="delete_reject",
        label="管理员驳回删除申请",
    )
    db.commit()
    db.refresh(request)
    return request


def cancel_delete_request(
    db: Session,
    request_id: int,
    payload: OpsDeleteRequestActionRequest,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDeleteRequest:
    """申请人撤回删除申请。"""
    request = _get_pending_request(db, request_id, data_scope)
    if request.requester_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有申请人可以撤回删除申请")
    unit = get_unit(db, request.unit_id, data_scope, for_update=True)
    _resolve_request(db, request, unit, actor, "cancelled", payload.note)
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="delete_cancel",
        label="申请人撤回删除申请",
    )
    db.commit()
    db.refresh(request)
    return request


def purge_units(
    db: Session,
    unit_ids: list[int],
    purge_all: bool,
    actor: User,
    data_scope: DataScope | None,
) -> tuple[int, list[int]]:
    """彻底删除回收站单位并生成删除凭证。"""
    if purge_all and unit_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能同时指定单位 ID 和清空回收站")
    if not purge_all and not unit_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请选择要彻底删除的单位，或确认清空回收站",
        )

    stmt = apply_ops_scope(select(OpsUnit).where(OpsUnit.deleted_at.is_not(None)), data_scope)
    stmt = _lock_purge_units(stmt)
    if purge_all:
        units = list(db.execute(stmt).scalars())
        missing: list[int] = []
    else:
        unique_ids = sorted(set(unit_ids))
        units = list(db.execute(stmt.where(OpsUnit.id.in_(unique_ids))).scalars())
        found_ids = {unit.id for unit in units}
        missing = [unit_id for unit_id in unique_ids if unit_id not in found_ids]

    records = _purge_loaded_units(
        db,
        units,
        purged_by_id=actor.id,
        purged_by_name=actor.display_name or actor.username,
    )
    db.commit()
    if records:
        cleanup_purge_files(db, [record.id for record in records])
    return len(units), missing


def _lock_purge_units(stmt):
    # 和恢复操作竞争同一行锁，取得锁时数据库会重新检查回收站条件。
    return stmt.order_by(OpsUnit.id).with_for_update(of=OpsUnit).execution_options(populate_existing=True).options(
        selectinload(OpsUnit.servers),
        selectinload(OpsUnit.deployments),
        selectinload(OpsUnit.databases),
        selectinload(OpsUnit.attachments),
    )


def purge_due_units(db: Session, now: datetime | None = None) -> int:
    """清理已到保留期的回收站单位，并生成系统自动清理凭证。"""
    due_at = now or utcnow()
    units = list(
        db.execute(
            _lock_purge_units(
                select(OpsUnit).where(
                    OpsUnit.deleted_at.is_not(None),
                    OpsUnit.purge_after.is_not(None),
                    OpsUnit.purge_after <= due_at,
                )
            )
        ).scalars()
    )
    if not units:
        return 0
    _purge_loaded_units(
        db,
        units,
        purged_by_id=None,
        purged_by_name="系统自动清理",
    )
    db.commit()
    return len(units)


def list_purge_records(
    db: Session,
    page: int,
    page_size: int,
    data_scope: DataScope | None,
) -> tuple[list[OpsPurgeRecord], int]:
    """查询删除凭证，按单位删除前的归属快照裁剪。"""
    stmt = select(OpsPurgeRecord)
    if data_scope is not None and not data_scope.unrestricted:
        conditions = []
        if data_scope.dept_ids:
            conditions.append(OpsPurgeRecord.unit_dept_id_snapshot.in_(data_scope.dept_ids))
        if data_scope.include_self and data_scope.user_id is not None:
            # 快照列可空；SQL 的 NULL = id 不成立，显式排除空值避免误匹配。
            conditions.append(OpsPurgeRecord.unit_owner_id_snapshot == data_scope.user_id)
            conditions.append(OpsPurgeRecord.unit_created_by_id_snapshot == data_scope.user_id)
        # 历史凭证没有归属快照，无法证明在范围内，只允许不受限管理员查看。
        stmt = stmt.where(_purge_scope_filter(*conditions)) if conditions else stmt.where(false())

    total = db.execute(
        select(func.count()).select_from(stmt.order_by(None).subquery())
    ).scalar_one()
    rows = list(
        db.execute(
            stmt
            .order_by(OpsPurgeRecord.purged_at.desc(), OpsPurgeRecord.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars()
    )
    return rows, total


def _get_pending_request(db: Session, request_id: int, data_scope: DataScope | None) -> OpsDeleteRequest:
    """按 ID 读取待审批申请。"""
    stmt = (
        select(OpsDeleteRequest)
        .join(OpsUnit, OpsUnit.id == OpsDeleteRequest.unit_id)
        .where(OpsDeleteRequest.id == request_id, OpsDeleteRequest.status == "pending")
    )
    stmt = apply_ops_scope(stmt, data_scope).options(selectinload(OpsDeleteRequest.unit))
    stmt = stmt.with_for_update(of=OpsDeleteRequest)
    request = db.execute(stmt).unique().scalar_one_or_none()
    if request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="待审批删除申请不存在")
    return request


def _purge_scope_filter(*conditions):
    """历史凭证没有归属快照时保持不可见，其余条件按部门或本人取并集。"""
    return conditions[0] if len(conditions) == 1 else or_(*conditions)


def _resolve_request(
    db: Session,
    request: OpsDeleteRequest,
    unit: OpsUnit,
    actor: User,
    request_status: str,
    note: str | None,
) -> None:
    """写入驳回或撤回结果并解除冻结。"""
    now = utcnow()
    request.status = request_status
    request.reviewer_id = actor.id
    request.reviewer_name = actor.display_name or actor.username
    request.reviewed_at = now
    request.review_note = note
    request.requester_read_at = now if request.requester_id == actor.id else None
    request.is_self_approved = request.requester_id == actor.id
    unit.delete_requested_at = None


def _latest_approved_request(db: Session, unit_id: int) -> OpsDeleteRequest | None:
    """取最近一次审批通过的申请，供删除凭证复制。"""
    return db.execute(
        select(OpsDeleteRequest)
        .where(OpsDeleteRequest.unit_id == unit_id, OpsDeleteRequest.status == "approved")
        .order_by(OpsDeleteRequest.reviewed_at.desc(), OpsDeleteRequest.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def _purge_loaded_units(
    db: Session,
    units: list[OpsUnit],
    *,
    purged_by_id: int | None,
    purged_by_name: str,
) -> list[OpsPurgeRecord]:
    """将删除凭证、待清理附件和业务删除提交到同一事务。"""
    now = utcnow()
    records: list[OpsPurgeRecord] = []
    for unit in units:
        request = _latest_approved_request(db, unit.id)
        change_count = db.execute(
            select(func.count(OpsChangeLog.id)).where(OpsChangeLog.unit_id == unit.id)
        ).scalar_one()
        record = OpsPurgeRecord(
            certificate_no=f"OPS-DEL-{now:%Y%m%d}-{unit.id}-{uuid4().hex[:6].upper()}",
            unit_id_snapshot=unit.id,
            unit_code_snapshot=unit.code,
            unit_name_snapshot=unit.name,
            unit_dept_id_snapshot=unit.dept_id,
            unit_owner_id_snapshot=unit.owner_id,
            unit_created_by_id_snapshot=unit.created_by_id,
            request_id_snapshot=request.id if request else None,
            requester_id=(request.requester_id if request else unit.deleted_by_id),
            requester_name=(
                request.requester_name
                if request
                else (unit.deleter.display_name if unit.deleter else None)
            ),
            requested_at=request.requested_at if request else unit.deleted_at,
            reason=request.reason if request else None,
            reviewer_id=request.reviewer_id if request else None,
            reviewer_name=request.reviewer_name if request else None,
            reviewed_at=request.reviewed_at if request else None,
            review_note=request.review_note if request else None,
            is_self_approved=request.is_self_approved if request else False,
            purged_by_id=purged_by_id,
            purged_by_name=purged_by_name,
            purged_at=now,
            server_count=len(unit.servers),
            deployment_count=len(unit.deployments),
            database_count=len(unit.databases),
            attachment_count=len(unit.attachments),
            change_log_count=int(change_count),
            pending_storage_keys=[attachment.storage_key for attachment in unit.attachments],
        )
        db.add(record)
        records.append(record)
        db.delete(unit)
    return records


def cleanup_purge_files(db: Session, record_ids: list[int] | None = None) -> int:
    """删除凭证中的待清理附件，失败项保留到下次定时重试。"""
    stmt = select(OpsPurgeRecord).where(OpsPurgeRecord.pending_storage_keys != [])
    if record_ids is not None:
        stmt = stmt.where(OpsPurgeRecord.id.in_(record_ids))
    records = db.execute(
        stmt.order_by(OpsPurgeRecord.id)
        .with_for_update(of=OpsPurgeRecord, skip_locked=True)
        .execution_options(populate_existing=True)
    ).scalars().all()
    removed = 0
    storage = get_storage()
    for record in records:
        remaining = []
        for storage_key in record.pending_storage_keys:
            try:
                storage.delete(storage_key)
            except Exception:
                remaining.append(storage_key)
                logger.warning("清理运维档案附件失败: %s", storage_key, exc_info=True)
            else:
                removed += 1
        record.pending_storage_keys = remaining
    db.commit()
    return removed
