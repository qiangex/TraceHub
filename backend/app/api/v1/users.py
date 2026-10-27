"""用户管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.data_scope import can_access_user, resolve_data_scope
from app.core.deps import CurrentUser, DbSession, require_menu_access, require_permission
from app.models import User
from app.schemas.user import UserBrief, UserCreate, UserOut, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["用户"])


@router.get("", response_model=list[UserOut], summary="用户列表")
def list_users(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_user"))],
    include_inactive: bool = False,
    keyword: Annotated[str | None, Query(description="账号、姓名、邮箱或手机号关键词")] = None,
    dept_id: Annotated[int | None, Query(description="部门 ID")] = None,
) -> list[UserOut]:
    return [
        UserOut.model_validate(user)
        for user in user_service.list_users(db, include_inactive, keyword, dept_id)
    ]


@router.get("/options", response_model=list[UserBrief], summary="用户下拉选项")
def user_options(
    db: DbSession,
    user: Annotated[
        User,
        Depends(
            require_menu_access(
                "inbox",
                "records_projects",
                "records_ledger",
                "records_search",
                "records_board",
                "summary_reports",
                "summary_worklogs",
                "repositories_manage",
                "repositories_commits",
                "repositories_status",
                "sys_dept",
                "sys_user",
            )
        ),
    ],
    include_inactive: bool = False,
) -> list[UserBrief]:
    data_scope = resolve_data_scope(db, user)
    return [
        UserBrief.model_validate(item)
        for item in user_service.list_users(db, include_inactive=include_inactive)
        if can_access_user(item, data_scope)
    ]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="新增用户")
def create_user(
    payload: UserCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_permission("system:user:add"))],
) -> UserOut:
    return UserOut.model_validate(user_service.create_user(db, payload, actor))


@router.patch("/{user_id}", response_model=UserOut, summary="更新用户")
def update_user(user_id: int, payload: UserUpdate, db: DbSession, actor: CurrentUser) -> UserOut:
    target = user_service.get_user(db, user_id)
    return UserOut.model_validate(user_service.update_user_as_actor(db, target, payload, actor))


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
def delete_user(
    user_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_permission("system:user:remove"))],
) -> None:
    user_service.delete_user(db, user_service.get_user(db, user_id), actor)
