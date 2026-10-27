"""代码仓库管理与提交记录。"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from fastapi import status as http_status

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_permission
from app.core.time import local_day_bounds
from app.db.session import session_engine
from app.models import User
from app.schemas.code_repository import (
    CodeCommitDetailOut,
    CodeCommitOut,
    RepositoryCreate,
    RepositoryOut,
    RepositorySyncOut,
    RepositoryUpdate,
)
from app.schemas.common import Page
from app.services import code_repository_service
from app.workers.svn_sync import run_repository_sync

router = APIRouter(prefix="/code", tags=["代码仓库"])

CODE_READ_MENUS = (
    "repositories_manage",
    "repositories_commits",
    "repositories_status",
)

PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("/repositories", response_model=list[RepositoryOut], summary="代码仓库列表")
def list_repositories(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*CODE_READ_MENUS))],
) -> list[RepositoryOut]:
    return [
        RepositoryOut.model_validate(repository)
        for repository in code_repository_service.list_repositories(
            db,
            data_scope=resolve_data_scope(db, user),
        )
    ]


@router.post(
    "/repositories",
    response_model=RepositoryOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="新增代码仓库",
)
def create_repository(
    payload: RepositoryCreate,
    db: DbSession,
    user: Annotated[User, Depends(require_permission("repositories:add"))],
) -> RepositoryOut:
    return RepositoryOut.model_validate(
        code_repository_service.create_repository(
            db,
            payload,
            data_scope=resolve_data_scope(db, user),
        )
    )


@router.patch("/repositories/{repository_id}", response_model=RepositoryOut, summary="更新代码仓库")
def update_repository(
    repository_id: int,
    payload: RepositoryUpdate,
    db: DbSession,
    user: Annotated[User, Depends(require_permission("repositories:edit"))],
) -> RepositoryOut:
    data_scope = resolve_data_scope(db, user)
    repository = code_repository_service.get_repository(db, repository_id, data_scope=data_scope)
    return RepositoryOut.model_validate(
        code_repository_service.update_repository(
            db,
            repository,
            payload,
            data_scope=data_scope,
        )
    )


@router.delete(
    "/repositories/{repository_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="删除代码仓库",
)
def delete_repository(
    repository_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_permission("repositories:remove"))],
) -> None:
    code_repository_service.delete_repository(
        db,
        code_repository_service.get_repository(
            db,
            repository_id,
            data_scope=resolve_data_scope(db, user),
        ),
    )


@router.post(
    "/repositories/{repository_id}/sync",
    response_model=RepositorySyncOut,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="异步拉取全部 SVN 提交",
)
def sync_repository(
    repository_id: int,
    background_tasks: BackgroundTasks,
    db: DbSession,
    user: Annotated[User, Depends(require_permission("repositories:sync"))],
) -> RepositorySyncOut:
    data_scope = resolve_data_scope(db, user)
    repository = code_repository_service.get_repository(db, repository_id, data_scope=data_scope)
    state = code_repository_service.start_repository_sync(db, repository)
    background_tasks.add_task(run_repository_sync, repository.id, user.id, session_engine(db))
    return state


@router.get(
    "/repositories/{repository_id}/sync",
    response_model=RepositorySyncOut,
    summary="SVN 拉取任务状态",
)
def get_repository_sync_status(
    repository_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_permission("repositories:sync"))],
) -> RepositorySyncOut:
    data_scope = resolve_data_scope(db, user)
    repository = code_repository_service.get_repository(db, repository_id, data_scope=data_scope)
    return code_repository_service.repository_sync_out(repository)


@router.get("/commits", response_model=Page[CodeCommitOut], summary="提交记录")
def list_commits(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*CODE_READ_MENUS))],
    repository_id: Annotated[int | None, Query(description="代码仓库 ID")] = None,
    project_id: Annotated[int | None, Query(description="项目 ID")] = None,
    keyword: Annotated[str | None, Query(max_length=200, description="提交说明关键词")] = None,
    start_date: Annotated[date | None, Query(description="提交日期不早于")] = None,
    end_date: Annotated[date | None, Query(description="提交日期不晚于")] = None,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> Page[CodeCommitOut]:
    start_at = local_day_bounds(start_date)[0] if start_date else None
    end_at = local_day_bounds(end_date)[1] if end_date else None
    commits, total = code_repository_service.list_commits(
        db,
        data_scope=resolve_data_scope(db, user),
        repository_id=repository_id,
        project_id=project_id,
        keyword=keyword,
        start_at=start_at,
        end_at=end_at,
        page=page,
        page_size=page_size,
    )
    return Page[CodeCommitOut](
        items=[CodeCommitOut.model_validate(commit) for commit in commits],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/commits/{commit_id}",
    response_model=CodeCommitDetailOut,
    summary="提交详情与代码差异",
)
def get_commit_detail(
    commit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*CODE_READ_MENUS))],
) -> CodeCommitDetailOut:
    commit = code_repository_service.get_commit(
        db,
        commit_id,
        data_scope=resolve_data_scope(db, user),
    )
    return code_repository_service.build_commit_detail(commit)
