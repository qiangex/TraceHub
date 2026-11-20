"""菜单管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_SYSTEM_MENU_ADD, PERM_SYSTEM_MENU_EDIT, PERM_SYSTEM_MENU_REMOVE
from app.models import User
from app.schemas.system.menu import MenuCascadeDelete, MenuCreate, MenuNode, MenuOut, MenuUpdate
from app.services.system import menu as menu_service

router = APIRouter(prefix="/system/menus", tags=["菜单"])


@router.get("/tree", response_model=list[MenuNode], summary="菜单树")
def list_menu_tree(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_menu"))],
    keyword: Annotated[str | None, Query(description="菜单名称、路由名或权限标识关键词")] = None,
    menu_status: Annotated[str | None, Query(alias="status", description="菜单状态：0 正常，1 停用")] = None,
) -> list[MenuNode]:
    """菜单树。"""
    return menu_service.build_menu_tree(db, keyword, menu_status)


@router.get("/routes", response_model=dict[str, dict[str, str]], summary="可绑定静态路由")
def list_menu_routes(
    _: Annotated[User, Depends(require_menu_access("sys_menu"))],
) -> dict[str, dict[str, str]]:
    """可绑定静态路由。"""
    return menu_service.STATIC_ROUTES


@router.post("", response_model=MenuOut, status_code=status.HTTP_201_CREATED, summary="新增菜单")
def create_menu(
    payload: MenuCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_MENU_ADD, "sys_menu"))],
) -> MenuOut:
    """新增菜单。"""
    return MenuOut.model_validate(menu_service.create_menu(db, payload, actor))


@router.post("/cascade-delete", status_code=status.HTTP_204_NO_CONTENT, summary="级联删除菜单")
def cascade_delete_menus(
    payload: MenuCascadeDelete,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_MENU_REMOVE, "sys_menu"))],
) -> None:
    """级联删除菜单。"""
    menu_service.cascade_delete_menus(db, payload.menu_ids)


@router.patch("/{menu_id}", response_model=MenuOut, summary="更新菜单")
def update_menu(
    menu_id: int,
    payload: MenuUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_MENU_EDIT, "sys_menu"))],
) -> MenuOut:
    """更新菜单。"""
    return MenuOut.model_validate(menu_service.update_menu(db, menu_service.get_menu(db, menu_id), payload, actor))


@router.delete("/{menu_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除菜单")
def delete_menu(
    menu_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_MENU_REMOVE, "sys_menu"))],
) -> None:
    """删除菜单。"""
    menu_service.delete_menu(db, menu_service.get_menu(db, menu_id))
