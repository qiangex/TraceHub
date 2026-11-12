"""角色与权限分配。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_SYSTEM_ROLE_ADD,
    PERM_SYSTEM_ROLE_ASSIGN,
    PERM_SYSTEM_ROLE_EDIT,
    PERM_SYSTEM_ROLE_MEMBER,
    PERM_SYSTEM_ROLE_REMOVE,
)
from app.models import User
from app.schemas.system.menu import MenuNode
from app.schemas.system.role import (
    RoleBrief,
    RoleCreate,
    RoleDetail,
    RoleOut,
    RolePermissionUpdate,
    RoleUpdate,
    RoleUserUpdate,
)
from app.schemas.system.user import UserOut
from app.services.system import role as role_service

router = APIRouter(prefix="/system/roles", tags=["角色"])


@router.get("", response_model=list[RoleOut], summary="角色列表")
def list_roles(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_role"))],
    keyword: Annotated[str | None, Query(description="角色名称或标识关键词")] = None,
    role_status: Annotated[str | None, Query(alias="status", description="角色状态：0 正常，1 停用")] = None,
) -> list[RoleOut]:
    """角色列表。"""
    return role_service.list_roles(db, keyword, role_status)


@router.get("/options", response_model=list[RoleBrief], summary="角色下拉选项")
def list_role_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_user"))],
) -> list[RoleBrief]:
    """角色下拉选项。"""
    return role_service.list_role_options(db)


@router.get("/menu-options", response_model=list[MenuNode], summary="角色权限分配菜单树")
def list_role_menu_options(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_ASSIGN, "sys_role"))],
) -> list[MenuNode]:
    """角色权限分配菜单树。"""
    return role_service.list_role_menu_options(db, actor)


@router.get("/{role_id}", response_model=RoleDetail, summary="角色详情")
def get_role_detail(
    role_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_role"))],
) -> RoleDetail:
    """角色详情。"""
    return role_service.get_role_detail(db, role_service.get_role(db, role_id))


@router.post("", response_model=RoleDetail, status_code=status.HTTP_201_CREATED, summary="新增角色")
def create_role(
    payload: RoleCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_ADD, "sys_role"))],
) -> RoleDetail:
    """新增角色。"""
    return role_service.get_role_detail(db, role_service.create_role(db, payload))


@router.patch("/{role_id}", response_model=RoleDetail, summary="更新角色")
def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_EDIT, "sys_role"))],
) -> RoleDetail:
    """更新角色。"""
    role = role_service.get_role(db, role_id)
    return role_service.get_role_detail(db, role_service.update_role(db, role, payload, actor))


@router.put("/{role_id}/permissions", response_model=RoleDetail, summary="分配角色权限")
def assign_role_permissions(
    role_id: int,
    payload: RolePermissionUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_ASSIGN, "sys_role"))],
) -> RoleDetail:
    """分配角色权限。"""
    role = role_service.get_role(db, role_id)
    return role_service.assign_role_permissions(db, role, payload, actor)


@router.get("/{role_id}/users", response_model=list[UserOut], summary="角色用户列表")
def list_role_users(
    role_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_MEMBER, "sys_role"))],
) -> list[UserOut]:
    """角色用户列表。"""
    role = role_service.get_role(db, role_id)
    return [
        UserOut.model_validate(user)
        for user in role_service.list_role_users(db, role, resolve_data_scope(db, actor))
    ]


@router.get("/{role_id}/user-options", response_model=list[UserOut], summary="角色候选用户")
def list_role_user_options(
    role_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_MEMBER, "sys_role"))],
) -> list[UserOut]:
    """角色候选用户。"""
    role_service.get_role(db, role_id)
    return [
        UserOut.model_validate(user)
        for user in role_service.list_role_user_options(db, resolve_data_scope(db, actor))
    ]


@router.put("/{role_id}/users", response_model=list[UserOut], summary="同步角色用户")
def update_role_users(
    role_id: int,
    payload: RoleUserUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_MEMBER, "sys_role"))],
) -> list[UserOut]:
    """同步角色用户。"""
    role = role_service.get_role(db, role_id)
    users = role_service.set_role_users(db, role, payload.user_ids, actor)
    return [UserOut.model_validate(user) for user in users]


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除角色")
def delete_role(
    role_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_ROLE_REMOVE, "sys_role"))],
) -> None:
    """删除角色。"""
    role_service.delete_role(db, role_service.get_role(db, role_id), actor)
