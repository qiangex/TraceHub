"""数据库接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi import status as http_status

from app.api.v1.ops.shared import OPS_READ_MENUS, OPS_WRITE_MENUS
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_OPS_DATABASE_ADD,
    PERM_OPS_DATABASE_EDIT,
    PERM_OPS_DATABASE_REMOVE,
    PERM_OPS_SECRET_VIEW,
)
from app.models import User
from app.schemas.ops import (
    OpsDatabaseCreate,
    OpsDatabaseOut,
    OpsDatabaseSecretOut,
    OpsDatabaseUpdate,
)
from app.services.ops import database as database_service

router = APIRouter(prefix="/ops", tags=["运维数据库"])


@router.get("/units/{unit_id}/databases", response_model=list[OpsDatabaseOut], summary="数据库列表")
def list_databases(
    unit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="包含已删除数据库")] = False,
):
    """数据库列表。"""
    return [
        OpsDatabaseOut.model_validate(database)
        for database in database_service.list_databases(
            db,
            unit_id,
            resolve_data_scope(db, user),
            include_deleted=include_deleted,
        )
    ]


@router.post(
    "/units/{unit_id}/databases",
    response_model=OpsDatabaseOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="新增数据库",
)
def create_database(
    unit_id: int,
    payload: OpsDatabaseCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DATABASE_ADD, *OPS_WRITE_MENUS))],
):
    """新增数据库。"""
    return OpsDatabaseOut.model_validate(
        database_service.create_database(
            db, unit_id, payload, actor, resolve_data_scope(db, actor)
        )
    )


@router.patch("/databases/{database_id}", response_model=OpsDatabaseOut, summary="更新数据库")
def update_database(
    database_id: int,
    payload: OpsDatabaseUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DATABASE_EDIT, *OPS_WRITE_MENUS))],
):
    """更新数据库。"""
    data_scope = resolve_data_scope(db, actor)
    database = database_service.get_database(db, database_id, data_scope)
    return OpsDatabaseOut.model_validate(
        database_service.update_database(db, database, payload, actor, data_scope)
    )


@router.delete(
    "/databases/{database_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="删除数据库",
)
def delete_database(
    database_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DATABASE_REMOVE, *OPS_WRITE_MENUS))],
) -> None:
    """数据库移入回收站。"""
    data_scope = resolve_data_scope(db, actor)
    database = database_service.get_database(db, database_id, data_scope)
    database_service.delete_database(db, database, actor, data_scope)


@router.post(
    "/databases/{database_id}/restore",
    response_model=OpsDatabaseOut,
    summary="恢复数据库",
)
def restore_database(
    database_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DATABASE_EDIT, *OPS_WRITE_MENUS))],
):
    """恢复数据库。"""
    data_scope = resolve_data_scope(db, actor)
    database = database_service.get_database(
        db, database_id, data_scope, include_deleted=True
    )
    return OpsDatabaseOut.model_validate(
        database_service.restore_database(db, database, actor, data_scope)
    )


@router.post("/databases/{database_id}/secret/reveal", response_model=OpsDatabaseSecretOut, summary="查看数据库密码")
def reveal_database_secret(
    database_id: int,
    response: Response,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_SECRET_VIEW, *OPS_READ_MENUS))],
):
    """查看数据库密码明文并写入审计。"""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    data_scope = resolve_data_scope(db, actor)
    database = database_service.get_database(db, database_id, data_scope)
    return database_service.reveal_database_secret(db, database, actor, data_scope)
