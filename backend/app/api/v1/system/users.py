"""用户管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.data_scope import resolve_data_scope
from app.core.deps import CurrentUser, DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_SYSTEM_USER_ADD, PERM_SYSTEM_USER_REMOVE
from app.models import User
from app.schemas.system.user import UserBrief, UserCreate, UserOut, UserUpdate
from app.services.system import user as user_service

router = APIRouter(prefix="/system/users", tags=["用户"])


@router.get("", response_model=list[UserOut], summary="用户列表")
def list_users(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access("sys_user"))],
    include_inactive: bool = False,
    keyword: Annotated[str | None, Query(description="账号、姓名、邮箱或手机号关键词")] = None,
    dept_id: Annotated[int | None, Query(description="部门 ID")] = None,
) -> list[UserOut]:
    """用户列表。"""
    return [
        UserOut.model_validate(user)
        for user in user_service.list_users(
            db,
            include_inactive,
            keyword,
            dept_id,
            data_scope=resolve_data_scope(db, actor),
        )
    ]


@router.get("/options", response_model=list[UserBrief], summary="用户下拉选项")
def list_user_options(
    db: DbSession,
    user: Annotated[
        User,
        Depends(
            require_menu_access(
                "inbox",
                "ledger_projects",
                "ledger_items",
                "search",
                "ledger_board",
                "summary_reports",
                "summary_worklogs",
                "ops_units",
                "sys_dept",
                "sys_user",
            )
        ),
    ],
    include_inactive: bool = False,
) -> list[UserBrief]:
    """用户下拉选项。"""
    data_scope = resolve_data_scope(db, user)
    return [
        UserBrief.model_validate(item)
        for item in user_service.list_users(
            db,
            include_inactive=include_inactive,
            data_scope=data_scope,
        )
    ]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="新增用户")
def create_user(
    payload: UserCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_USER_ADD, "sys_user"))],
) -> UserOut:
    """新增用户。"""
    return UserOut.model_validate(user_service.create_user(db, payload, actor))


@router.patch("/{user_id}", response_model=UserOut, summary="更新用户")
def update_user(user_id: int, payload: UserUpdate, db: DbSession, actor: CurrentUser) -> UserOut:
    """更新用户。"""
    target = user_service.get_user(db, user_id)
    return UserOut.model_validate(user_service.update_user_as_actor(db, target, payload, actor))


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
def delete_user(
    user_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_SYSTEM_USER_REMOVE, "sys_user"))],
) -> None:
    """删除用户。"""
    user_service.delete_user(db, user_service.get_user(db, user_id), actor)
