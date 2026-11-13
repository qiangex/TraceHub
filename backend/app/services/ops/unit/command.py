"""被运维单位写入、锁定、回收站。"""

from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.data_scope import (
    DataScope,
    assignable_dept_ids,
    can_access_user,
    default_business_dept_id,
)
from app.core.permissions import PERM_OPS_UNIT_DELETE_APPROVE, has_permission
from app.db.base import utcnow
from app.models import OpsUnit, User
from app.schemas.ops.unit import OpsLockRequest, OpsUnitCreate, OpsUnitUpdate, OpsUnlockRequest
from app.services.ops.change_log import add_action_log, add_field_changes
from app.services.ops.unit.access import ensure_unit_editable

UNIT_FIELDS = (
    "code",
    "name",
    "short_name",
    "unit_type",
    "industry",
    "region",
    "status",
    "dept_id",
    "owner_id",
    "contact_name",
    "contact_phone",
    "contact_email",
    "address",
    "remark",
)

UNIT_FIELD_LABELS = {
    "code": "单位编码",
    "name": "单位名称",
    "short_name": "单位简称",
    "unit_type": "单位类型",
    "industry": "行业",
    "region": "区域",
    "status": "单位状态",
    "dept_id": "归属部门",
    "owner_id": "运维负责人",
    "contact_name": "联系人",
    "contact_phone": "联系电话",
    "contact_email": "联系邮箱",
    "address": "地址",
    "remark": "备注",
}


def create_unit(db: Session, payload: OpsUnitCreate, actor: User, data_scope: DataScope) -> OpsUnit:
    """创建被运维单位。"""
    if payload.code is not None:
        exists = db.execute(select(OpsUnit.id).where(OpsUnit.code == payload.code)).scalar_one_or_none()
        if exists is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="单位编码已存在")

    dept_id = default_business_dept_id(db, actor, data_scope, payload.dept_id)
    if dept_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择有权限的归属部门")
    _ensure_owner(db, payload.owner_id, data_scope)

    data = payload.model_dump(exclude={"dept_id"})
    unit = OpsUnit(**data, dept_id=dept_id, created_by_id=actor.id)
    db.add(unit)
    db.flush()
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="create",
        label="创建被运维单位",
    )
    db.commit()
    db.refresh(unit)
    return unit


def update_unit(
    db: Session,
    unit: OpsUnit,
    payload: OpsUnitUpdate,
    actor: User,
    data_scope: DataScope,
) -> OpsUnit:
    """更新单位字段并逐项留痕。"""
    ensure_unit_editable(unit)
    data = payload.model_dump(exclude_unset=True)
    if "code" in data and data["code"] is not None and data["code"] != unit.code:
        exists = db.execute(
            select(OpsUnit.id).where(OpsUnit.code == data["code"], OpsUnit.id != unit.id)
        ).scalar_one_or_none()
        if exists is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="单位编码已存在")
    if "dept_id" in data:
        allowed = assignable_dept_ids(db, actor, data_scope)
        if data["dept_id"] not in allowed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择有权限的归属部门")
    if "owner_id" in data:
        _ensure_owner(db, data["owner_id"], data_scope)

    changes = []
    for field_name in UNIT_FIELDS:
        if field_name not in data:
            continue
        before = getattr(unit, field_name)
        after = data[field_name]
        if before != after:
            changes.append((field_name, UNIT_FIELD_LABELS[field_name], before, after, False))
            setattr(unit, field_name, after)
    add_field_changes(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        changes=changes,
    )
    db.commit()
    db.refresh(unit)
    return unit


def lock_unit(db: Session, unit: OpsUnit, payload: OpsLockRequest, actor: User) -> OpsUnit:
    """创建人锁定单位；锁定只阻止删除。"""
    ensure_unit_editable(unit)
    if unit.created_by_id != actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有创建人可以锁定该单位")
    if unit.is_locked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="单位已经锁定")
    unit.is_locked = True
    unit.locked_at = utcnow()
    unit.locked_by_id = actor.id
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="lock",
        label="锁定单位" + (f"：{payload.reason}" if payload.reason else ""),
    )
    db.commit()
    db.refresh(unit)
    return unit


def unlock_unit(db: Session, unit: OpsUnit, payload: OpsUnlockRequest, actor: User) -> OpsUnit:
    """创建人或管理员解锁单位。"""
    ensure_unit_editable(unit)
    is_admin = has_permission(db, actor, PERM_OPS_UNIT_DELETE_APPROVE)
    if unit.created_by_id != actor.id and not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有创建人或系统管理员可以解锁")
    if unit.created_by_id != actor.id and not (payload.reason or "").strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="管理员强制解锁必须填写原因")
    if not unit.is_locked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="单位未锁定")
    unit.is_locked = False
    unit.locked_at = None
    unit.locked_by_id = None
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="unlock",
        label="解锁单位" + (f"：{payload.reason}" if payload.reason else ""),
    )
    db.commit()
    db.refresh(unit)
    return unit


def soft_delete_unit(db: Session, unit: OpsUnit, actor: User) -> OpsUnit:
    """未锁定单位移入回收站。"""
    ensure_unit_editable(unit)
    if unit.is_locked:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="单位已锁定，请提交删除申请由系统管理员确认",
        )
    _move_to_recycle(db, unit, actor)
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="delete",
        label="单位移入回收站",
    )
    db.commit()
    db.refresh(unit)
    return unit


def restore_unit(db: Session, unit: OpsUnit, actor: User) -> OpsUnit:
    """从回收站恢复单位。"""
    if unit.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="单位不在回收站")
    unit.deleted_at = None
    unit.deleted_by_id = None
    unit.purge_after = None
    add_action_log(
        db,
        unit,
        actor,
        entity_type="unit",
        entity_id=unit.id,
        entity_label=unit.name,
        action="restore",
        label="从回收站恢复单位",
    )
    db.commit()
    db.refresh(unit)
    return unit


def move_unit_to_recycle(db: Session, unit: OpsUnit, actor: User) -> None:
    """供审批通过时复用回收站时间规则。"""
    _move_to_recycle(db, unit, actor)


def _move_to_recycle(db: Session, unit: OpsUnit, actor: User) -> None:
    """写入回收站时间与保留期限。"""
    now = utcnow()
    unit.delete_requested_at = None
    unit.deleted_at = now
    unit.deleted_by_id = actor.id
    unit.purge_after = now + timedelta(days=max(settings.ops_recycle_retention_days, 1))


def _ensure_owner(db: Session, owner_id: int | None, data_scope: DataScope) -> None:
    """校验运维负责人在当前数据范围内。"""
    if owner_id is None:
        return
    owner = db.get(User, owner_id)
    if owner is None or not owner.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="运维负责人不存在或已停用")
    if not can_access_user(owner, data_scope):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能选择数据范围外的运维负责人")
