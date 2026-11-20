"""删除凭证接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.v1.ops.shared import OPS_READ_MENUS, PageParam, PageSizeParam
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_permission
from app.core.permissions import PERM_OPS_PURGE_RECORD_VIEW
from app.models import User
from app.schemas.common import Page
from app.schemas.ops import OpsPurgeRecordOut
from app.services.ops.unit import deletion as deletion_service

router = APIRouter(prefix="/ops", tags=["运维删除凭证"])


@router.get("/purge-records", response_model=Page[OpsPurgeRecordOut], summary="删除凭证列表")
def list_purge_records(
    db: DbSession,
    actor: Annotated[
        User,
        Depends(require_menu_permission(PERM_OPS_PURGE_RECORD_VIEW, *OPS_READ_MENUS)),
    ],
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    """删除凭证列表。"""
    rows, total = deletion_service.list_purge_records(
        db,
        page,
        page_size,
        resolve_data_scope(db, actor),
    )
    return Page[OpsPurgeRecordOut](
        items=[OpsPurgeRecordOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
