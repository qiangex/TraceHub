"""程序部署接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status

from app.api.v1.ops.shared import OPS_READ_MENUS, OPS_WRITE_MENUS
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_OPS_DEPLOYMENT_ADD,
    PERM_OPS_DEPLOYMENT_EDIT,
    PERM_OPS_DEPLOYMENT_REMOVE,
)
from app.models import User
from app.schemas.ops import OpsDeploymentCreate, OpsDeploymentOut, OpsDeploymentUpdate
from app.services.ops import deployment as deployment_service

router = APIRouter(prefix="/ops", tags=["运维程序部署"])


@router.get("/units/{unit_id}/deployments", response_model=list[OpsDeploymentOut], summary="单位程序部署列表")
def list_unit_deployments(
    unit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="包含已删除程序部署")] = False,
):
    """单位下全部程序部署。"""
    return [
        OpsDeploymentOut.model_validate(deployment)
        for deployment in deployment_service.list_unit_deployments(
            db,
            unit_id,
            resolve_data_scope(db, user),
            include_deleted=include_deleted,
        )
    ]


@router.get("/servers/{server_id}/deployments", response_model=list[OpsDeploymentOut], summary="程序部署列表")
def list_deployments(
    server_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="包含已删除程序部署")] = False,
):
    """程序部署列表。"""
    return [
        OpsDeploymentOut.model_validate(deployment)
        for deployment in deployment_service.list_deployments(
            db,
            server_id,
            resolve_data_scope(db, user),
            include_deleted=include_deleted,
        )
    ]


@router.post(
    "/servers/{server_id}/deployments",
    response_model=OpsDeploymentOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="新增程序部署",
)
def create_deployment(
    server_id: int,
    payload: OpsDeploymentCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DEPLOYMENT_ADD, *OPS_WRITE_MENUS))],
):
    """新增程序部署。"""
    return OpsDeploymentOut.model_validate(
        deployment_service.create_deployment(
            db, server_id, payload, actor, resolve_data_scope(db, actor)
        )
    )


@router.patch("/deployments/{deployment_id}", response_model=OpsDeploymentOut, summary="更新程序部署")
def update_deployment(
    deployment_id: int,
    payload: OpsDeploymentUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DEPLOYMENT_EDIT, *OPS_WRITE_MENUS))],
):
    """更新程序部署。"""
    data_scope = resolve_data_scope(db, actor)
    deployment = deployment_service.get_deployment(db, deployment_id, data_scope)
    return OpsDeploymentOut.model_validate(
        deployment_service.update_deployment(db, deployment, payload, actor, data_scope)
    )


@router.delete(
    "/deployments/{deployment_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="删除程序部署",
)
def delete_deployment(
    deployment_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DEPLOYMENT_REMOVE, *OPS_WRITE_MENUS))],
) -> None:
    """程序部署移入回收站。"""
    data_scope = resolve_data_scope(db, actor)
    deployment = deployment_service.get_deployment(db, deployment_id, data_scope)
    deployment_service.delete_deployment(db, deployment, actor, data_scope)


@router.post(
    "/deployments/{deployment_id}/restore",
    response_model=OpsDeploymentOut,
    summary="恢复程序部署",
)
def restore_deployment(
    deployment_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_DEPLOYMENT_EDIT, *OPS_WRITE_MENUS))],
):
    """恢复程序部署。"""
    data_scope = resolve_data_scope(db, actor)
    deployment = deployment_service.get_deployment(
        db, deployment_id, data_scope, include_deleted=True
    )
    return OpsDeploymentOut.model_validate(
        deployment_service.restore_deployment(db, deployment, actor, data_scope)
    )
