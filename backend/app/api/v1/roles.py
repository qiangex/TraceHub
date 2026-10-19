"""角色与权限分配。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import CurrentUser, DbSession, require_permission
from app.models import User
from app.schemas.role import RoleBrief, RoleCreate, RoleDetail, RoleMenuUpdate, RoleOut, RoleUpdate
from app.services import role_service

router = APIRouter(prefix="/roles", tags=["角色"])


@router.get("", response_model=list[RoleOut], summary="角色列表")
def list_roles(
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:role:list"))],
    keyword: Annotated[str | None, Query(description="角色名称或标识关键词")] = None,
    role_status: Annotated[str | None, Query(alias="status", description="角色状态：0 正常，1 停用")] = None,
) -> list[RoleOut]:
    return role_service.list_roles(db, keyword, role_status)


@router.get("/options", response_model=list[RoleBrief], summary="角色下拉选项")
def role_options(db: DbSession, _: CurrentUser) -> list[RoleBrief]:
    return role_service.list_role_options(db)


@router.get("/{role_id}", response_model=RoleDetail, summary="角色详情")
def role_detail(
    role_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:role:list"))],
) -> RoleDetail:
    return role_service.get_role_detail(db, role_service.get_role(db, role_id))


@router.post("", response_model=RoleDetail, status_code=status.HTTP_201_CREATED, summary="新增角色")
def create_role(
    payload: RoleCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:role:add"))],
) -> RoleDetail:
    return role_service.get_role_detail(db, role_service.create_role(db, payload))


@router.patch("/{role_id}", response_model=RoleDetail, summary="更新角色")
def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:role:edit"))],
) -> RoleDetail:
    role = role_service.get_role(db, role_id)
    return role_service.get_role_detail(db, role_service.update_role(db, role, payload))


@router.put("/{role_id}/menus", response_model=RoleDetail, summary="分配角色权限")
def assign_role_menus(
    role_id: int,
    payload: RoleMenuUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:role:assign"))],
) -> RoleDetail:
    return role_service.assign_role_menus(db, role_service.get_role(db, role_id), payload.menu_ids)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除角色")
def delete_role(
    role_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:role:remove"))],
) -> None:
    role_service.delete_role(db, role_service.get_role(db, role_id))
