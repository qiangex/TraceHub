"""部门管理。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.data_scope import assignable_dept_ids, resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_permission
from app.models import User
from app.schemas.dept import (
    DeptBrief,
    DeptCreate,
    DeptNode,
    DeptOut,
    DeptUpdate,
)
from app.services import dept_service

router = APIRouter(prefix="/depts", tags=["部门"])

BUSINESS_MENUS = (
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
)


@router.get("/tree", response_model=list[DeptNode], summary="部门树")
def dept_tree(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_dept"))],
    keyword: Annotated[str | None, Query(description="部门名称关键词")] = None,
    dept_status: Annotated[str | None, Query(alias="status", description="部门状态：0 正常，1 停用")] = None,
) -> list[DeptNode]:
    return dept_service.build_tree(db, keyword, dept_status)


@router.get("/options", response_model=list[DeptBrief], summary="部门树选项")
def dept_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_dept", "sys_user", "sys_role"))],
) -> list[DeptBrief]:
    return dept_service.build_options(db)


@router.get("/business-options", response_model=list[DeptBrief], summary="业务表单可选部门")
def business_dept_options(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*BUSINESS_MENUS))],
) -> list[DeptBrief]:
    data_scope = resolve_data_scope(db, user)
    return dept_service.build_options(db, assignable_dept_ids(db, user, data_scope))


@router.post("", response_model=DeptOut, status_code=status.HTTP_201_CREATED, summary="新增部门")
def create_dept(
    payload: DeptCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:dept:add"))],
) -> DeptOut:
    return DeptOut.model_validate(dept_service.create_dept(db, payload))


@router.patch("/{dept_id}", response_model=DeptOut, summary="更新部门")
def update_dept(
    dept_id: int,
    payload: DeptUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:dept:edit"))],
) -> DeptOut:
    dept = dept_service.get_dept(db, dept_id)
    return DeptOut.model_validate(dept_service.update_dept(db, dept, payload))


@router.delete("/{dept_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除部门")
def delete_dept(
    dept_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_permission("system:dept:remove"))],
) -> None:
    dept_service.delete_dept(db, dept_service.get_dept(db, dept_id))
