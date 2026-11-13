"""服务器接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi import status as http_status

from app.api.v1.ops.shared import OPS_READ_MENUS, OPS_WRITE_MENUS
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_OPS_SECRET_VIEW,
    PERM_OPS_SERVER_ADD,
    PERM_OPS_SERVER_EDIT,
    PERM_OPS_SERVER_REMOVE,
)
from app.models import User
from app.schemas.ops import OpsServerCreate, OpsServerOut, OpsServerSecretOut, OpsServerUpdate
from app.services.ops import server as server_service

router = APIRouter(prefix="/ops", tags=["运维服务器"])


@router.get("/units/{unit_id}/servers", response_model=list[OpsServerOut], summary="服务器列表")
def list_servers(
    unit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="包含已删除服务器")] = False,
):
    """服务器列表。"""
    return [
        OpsServerOut.model_validate(server)
        for server in server_service.list_servers(
            db,
            unit_id,
            resolve_data_scope(db, user),
            include_deleted=include_deleted,
        )
    ]


@router.post(
    "/units/{unit_id}/servers",
    response_model=OpsServerOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="新增服务器",
)
def create_server(
    unit_id: int,
    payload: OpsServerCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_SERVER_ADD, *OPS_WRITE_MENUS))],
):
    """新增服务器。"""
    return OpsServerOut.model_validate(
        server_service.create_server(db, unit_id, payload, actor, resolve_data_scope(db, actor))
    )


@router.patch("/servers/{server_id}", response_model=OpsServerOut, summary="更新服务器")
def update_server(
    server_id: int,
    payload: OpsServerUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_SERVER_EDIT, *OPS_WRITE_MENUS))],
):
    """更新服务器。"""
    data_scope = resolve_data_scope(db, actor)
    server = server_service.get_server(db, server_id, data_scope)
    return OpsServerOut.model_validate(
        server_service.update_server(db, server, payload, actor, data_scope)
    )


@router.delete("/servers/{server_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除服务器")
def delete_server(
    server_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_SERVER_REMOVE, *OPS_WRITE_MENUS))],
) -> None:
    """服务器移入回收站。"""
    data_scope = resolve_data_scope(db, actor)
    server = server_service.get_server(db, server_id, data_scope)
    server_service.delete_server(db, server, actor, data_scope)


@router.post("/servers/{server_id}/restore", response_model=OpsServerOut, summary="恢复服务器")
def restore_server(
    server_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_SERVER_EDIT, *OPS_WRITE_MENUS))],
):
    """恢复服务器。"""
    data_scope = resolve_data_scope(db, actor)
    server = server_service.get_server(db, server_id, data_scope, include_deleted=True)
    return OpsServerOut.model_validate(server_service.restore_server(db, server, actor, data_scope))


@router.post("/servers/{server_id}/secret/reveal", response_model=OpsServerSecretOut, summary="查看服务器密码")
def reveal_server_secret(
    server_id: int,
    response: Response,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_SECRET_VIEW, *OPS_READ_MENUS))],
):
    """查看服务器密码明文并写入审计。"""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    data_scope = resolve_data_scope(db, actor)
    server = server_service.get_server(db, server_id, data_scope)
    return server_service.reveal_server_secret(db, server, actor, data_scope)
