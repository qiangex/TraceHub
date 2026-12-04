"""删除审批接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status

from app.api.v1.ops.shared import OPS_READ_MENUS, OPS_WRITE_MENUS, PageParam, PageSizeParam
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_OPS_UNIT_DELETE_APPROVE,
    PERM_OPS_UNIT_REMOVE,
    has_permission,
)
from app.models import User
from app.schemas.common import Page
from app.schemas.ops import (
    OpsDeleteRequestActionRequest,
    OpsDeleteRequestCreate,
    OpsDeleteRequestOut,
)
from app.services.ops import unit as unit_service

router = APIRouter(prefix="/ops", tags=["运维删除审批"])


@router.post(
    "/units/{unit_id}/delete-requests",
    response_model=OpsDeleteRequestOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="提交删除申请",
)
def create_delete_request(
    unit_id: int,
    payload: OpsDeleteRequestCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_REMOVE, *OPS_WRITE_MENUS))],
):
    """创建人提交锁定单位删除申请。"""
    data_scope = resolve_data_scope(db, actor)
    unit = unit_service.get_unit(db, unit_id, data_scope, for_update=True)
    return OpsDeleteRequestOut.model_validate(
        unit_service.create_delete_request(db, unit, payload, actor)
    )


@router.get("/delete-requests", response_model=Page[OpsDeleteRequestOut], summary="删除申请列表")
def list_delete_requests(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    request_status: Annotated[str | None, Query(alias="status", description="申请状态")] = None,
    unit_id: Annotated[int | None, Query(description="单位 ID")] = None,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    """删除申请列表。"""
    data_scope = resolve_data_scope(db, user)
    requester_id = None if has_permission(db, user, PERM_OPS_UNIT_DELETE_APPROVE) else user.id
    rows, total = unit_service.list_delete_requests(
        db,
        data_scope,
        page,
        page_size,
        requester_id=requester_id,
        request_status=request_status,
        unit_id=unit_id,
    )
    return Page[OpsDeleteRequestOut](
        items=[OpsDeleteRequestOut.model_validate(request) for request in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/delete-requests/notices",
    response_model=Page[OpsDeleteRequestOut],
    summary="我的删除申请结果通知",
)
def list_delete_request_notices(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    page: PageParam = 1,
    page_size: PageSizeParam = 10,
):
    """申请人查看尚未读过的审批通过、驳回结果。"""
    rows, total = unit_service.list_delete_request_notices(db, user.id, page, page_size)
    return Page[OpsDeleteRequestOut](
        items=[OpsDeleteRequestOut.model_validate(request) for request in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/delete-requests/{request_id}/read",
    response_model=OpsDeleteRequestOut,
    summary="标记删除申请结果已读",
)
def mark_delete_notice_read(
    request_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
):
    """申请人查看审批结果后标记已读。"""
    return OpsDeleteRequestOut.model_validate(
        unit_service.mark_delete_notice_read(db, request_id, user.id)
    )


@router.post(
    "/delete-requests/{request_id}/approve",
    response_model=OpsDeleteRequestOut,
    summary="审批通过删除申请",
)
def approve_delete_request(
    request_id: int,
    payload: OpsDeleteRequestActionRequest,
    db: DbSession,
    actor: Annotated[
        User,
        Depends(require_menu_permission(PERM_OPS_UNIT_DELETE_APPROVE, *OPS_WRITE_MENUS)),
    ],
):
    """审批通过后单位移入回收站。"""
    return OpsDeleteRequestOut.model_validate(
        unit_service.approve_delete_request(
            db, request_id, payload, actor, resolve_data_scope(db, actor)
        )
    )


@router.post(
    "/delete-requests/{request_id}/reject",
    response_model=OpsDeleteRequestOut,
    summary="驳回删除申请",
)
def reject_delete_request(
    request_id: int,
    payload: OpsDeleteRequestActionRequest,
    db: DbSession,
    actor: Annotated[
        User,
        Depends(require_menu_permission(PERM_OPS_UNIT_DELETE_APPROVE, *OPS_WRITE_MENUS)),
    ],
):
    """驳回删除申请。"""
    return OpsDeleteRequestOut.model_validate(
        unit_service.reject_delete_request(
            db, request_id, payload, actor, resolve_data_scope(db, actor)
        )
    )


@router.post(
    "/delete-requests/{request_id}/cancel",
    response_model=OpsDeleteRequestOut,
    summary="撤回删除申请",
)
def cancel_delete_request(
    request_id: int,
    payload: OpsDeleteRequestActionRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_UNIT_REMOVE, *OPS_WRITE_MENUS))],
):
    """申请人撤回删除申请。"""
    return OpsDeleteRequestOut.model_validate(
        unit_service.cancel_delete_request(
            db, request_id, payload, actor, resolve_data_scope(db, actor)
        )
    )
