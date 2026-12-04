"""被运维单位接口。"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status

from app.api.v1.ops.shared import OPS_READ_MENUS, OPS_WRITE_MENUS, PageParam, PageSizeParam
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_OPS_CHANGE_VIEW,
    PERM_OPS_UNIT_ADD,
    PERM_OPS_UNIT_EDIT,
    PERM_OPS_UNIT_LOCK,
    PERM_OPS_UNIT_PURGE,
    PERM_OPS_UNIT_REMOVE,
    PERM_OPS_UNIT_RESTORE,
)
from app.core.time import local_day_bounds
from app.models import User
from app.schemas.common import Page
from app.schemas.ops import (
    OpsChangeLogOut,
    OpsLockRequest,
    OpsPurgeResult,
    OpsUnitBrief,
    OpsUnitCreate,
    OpsUnitDetail,
    OpsUnitPurgeRequest,
    OpsUnitUpdate,
    OpsUnlockRequest,
)
from app.services.ops import change_log as change_log_service
from app.services.ops import unit as unit_service
from app.services.ops.unit.query import OpsUnitFilters

router = APIRouter(prefix="/ops/units", tags=["运维档案"])


def get_unit_filters(
    keyword: Annotated[str | None, Query(max_length=200, description="单位编码、名称或联系人")] = None,
    dept_id: Annotated[int | None, Query(description="我方归属部门")] = None,
    owner_id: Annotated[int | None, Query(description="运维负责人")] = None,
    unit_status: Annotated[str | None, Query(alias="status", description="单位状态")] = None,
    environment_type: Annotated[str | None, Query(description="环境类型")] = None,
    database_type: Annotated[str | None, Query(description="数据库类型")] = None,
    locked: Annotated[bool | None, Query(description="锁定状态")] = None,
    deleted: Annotated[bool | None, Query(description="true 只看回收站")] = None,
    pending_delete: Annotated[bool | None, Query(description="true 只看待审批删除")] = None,
    sort: Annotated[str, Query(description="排序字段，前缀 - 表示倒序")] = "-updated_at",
) -> OpsUnitFilters:
    """单位列表筛选条件。"""
    return OpsUnitFilters(
        keyword=keyword,
        dept_id=dept_id,
        owner_id=owner_id,
        status=unit_status,
        environment_type=environment_type,
        database_type=database_type,
        locked=locked,
        deleted=deleted,
        pending_delete=pending_delete,
        sort=sort,
    )


FiltersDep = Annotated[OpsUnitFilters, Depends(get_unit_filters)]


@router.get("", response_model=Page[OpsUnitBrief], summary="被运维单位列表")
def list_units(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    filters: FiltersDep,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    """被运维单位列表。"""
    rows, total = unit_service.list_units(
        db,
        filters,
        page=page,
        page_size=page_size,
        data_scope=resolve_data_scope(db, user),
    )
    return Page[OpsUnitBrief](
        items=[OpsUnitBrief.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=OpsUnitDetail, status_code=http_status.HTTP_201_CREATED, summary="新增被运维单位")
def create_unit(
    payload: OpsUnitCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_ADD, *OPS_WRITE_MENUS))],
):
    """新增被运维单位。"""
    return OpsUnitDetail.model_validate(
        unit_service.create_unit(db, payload, actor, resolve_data_scope(db, actor))
    )


@router.post("/purge", response_model=OpsPurgeResult, summary="彻底删除回收站单位")
def purge_units(
    payload: OpsUnitPurgeRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_PURGE, *OPS_WRITE_MENUS))],
):
    """彻底删除回收站单位并生成删除凭证。"""
    purged, missing = unit_service.purge_units(
        db,
        payload.ids,
        payload.purge_all,
        actor,
        resolve_data_scope(db, actor),
    )
    return OpsPurgeResult(purged=purged, missing=missing)


@router.get("/{unit_id}", response_model=OpsUnitDetail, summary="被运维单位详情")
def get_unit(
    unit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="允许查看回收站单位")] = False,
):
    """被运维单位详情。"""
    unit = unit_service.get_unit(
        db,
        unit_id,
        resolve_data_scope(db, user),
        include_deleted=include_deleted,
    )
    return OpsUnitDetail.model_validate(unit)


@router.patch("/{unit_id}", response_model=OpsUnitDetail, summary="更新被运维单位")
def update_unit(
    unit_id: int,
    payload: OpsUnitUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_EDIT, *OPS_WRITE_MENUS))],
):
    """更新被运维单位。"""
    data_scope = resolve_data_scope(db, actor)
    unit = unit_service.get_unit(db, unit_id, data_scope, for_update=True)
    return OpsUnitDetail.model_validate(unit_service.update_unit(db, unit, payload, actor, data_scope))


@router.delete("/{unit_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="单位移入回收站")
def delete_unit(
    unit_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_REMOVE, *OPS_WRITE_MENUS))],
) -> None:
    """未锁定单位移入回收站。"""
    data_scope = resolve_data_scope(db, actor)
    unit = unit_service.get_unit(db, unit_id, data_scope, for_update=True)
    unit_service.soft_delete_unit(db, unit, actor)


@router.post("/{unit_id}/restore", response_model=OpsUnitDetail, summary="从回收站恢复单位")
def restore_unit(
    unit_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_RESTORE, *OPS_WRITE_MENUS))],
):
    """从回收站恢复单位。"""
    data_scope = resolve_data_scope(db, actor)
    unit = unit_service.get_unit(db, unit_id, data_scope, include_deleted=True, for_update=True)
    return OpsUnitDetail.model_validate(unit_service.restore_unit(db, unit, actor))


@router.post("/{unit_id}/lock", response_model=OpsUnitDetail, summary="锁定单位")
def lock_unit(
    unit_id: int,
    payload: OpsLockRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_LOCK, *OPS_WRITE_MENUS))],
):
    """创建人锁定单位。"""
    data_scope = resolve_data_scope(db, actor)
    unit = unit_service.get_unit(db, unit_id, data_scope, for_update=True)
    return OpsUnitDetail.model_validate(unit_service.lock_unit(db, unit, payload, actor))


@router.post("/{unit_id}/unlock", response_model=OpsUnitDetail, summary="解锁单位")
def unlock_unit(
    unit_id: int,
    payload: OpsUnlockRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_LOCK, *OPS_WRITE_MENUS))],
):
    """解锁单位。"""
    data_scope = resolve_data_scope(db, actor)
    unit = unit_service.get_unit(db, unit_id, data_scope, for_update=True)
    return OpsUnitDetail.model_validate(unit_service.unlock_unit(db, unit, payload, actor))


@router.get("/{unit_id}/changes", response_model=list[OpsChangeLogOut], summary="单位变更记录")
def list_unit_changes(
    unit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_permission(PERM_OPS_CHANGE_VIEW, *OPS_READ_MENUS))],
    entity_type: Annotated[str | None, Query(description="对象类型")] = None,
    actor_id: Annotated[int | None, Query(description="操作人")] = None,
    occurred_after: Annotated[date | None, Query(description="发生时间不早于")] = None,
    occurred_before: Annotated[date | None, Query(description="发生时间不晚于")] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 500,
):
    """单位变更记录。"""
    rows = change_log_service.list_changes(
        db,
        unit_id,
        resolve_data_scope(db, user),
        entity_type=entity_type,
        actor_id=actor_id,
        occurred_after=local_day_bounds(occurred_after)[0] if occurred_after else None,
        occurred_before=local_day_bounds(occurred_before)[1] if occurred_before else None,
        limit=limit,
    )
    return [OpsChangeLogOut.model_validate(row) for row in rows]
