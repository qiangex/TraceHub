"""资料库导入任务中心：批量创建、进度查看、草稿核对和确认入库。"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from fastapi import status as http_status

from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_IMPORT_ADD, PERM_IMPORT_COMMIT, PERM_IMPORT_RETRY
from app.db.session import session_engine
from app.models import LibraryImportTask, User
from app.schemas.common import Page
from app.schemas.library.import_parse import LibraryImportCommitResult, LibraryImportOptions
from app.schemas.library.import_task import (
    LibraryImportItemOut,
    LibraryImportTaskBatchCreateResult,
    LibraryImportTaskCommitRequest,
    LibraryImportTaskCreate,
    LibraryImportTaskDetail,
    LibraryImportTaskOut,
    LibraryImportTaskStats,
    LibraryImportTaskView,
)
from app.services.library import import_task as import_tasks
from app.services.library.parsing import get_import_options
from app.workers.library.inline import run_library_job

router = APIRouter(prefix="/library/import-tasks", tags=["导入任务"])

IMPORT_MENUS = ("library_imports", "library_documents", "ledger_items")
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("/options", response_model=LibraryImportOptions, summary="导入解析能力与限制")
def get_library_import_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
) -> LibraryImportOptions:
    """导入解析能力与限制。"""
    return get_import_options(db)


@router.get("/stats", response_model=LibraryImportTaskStats, summary="导入任务数量概览")
def get_import_task_stats(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
) -> LibraryImportTaskStats:
    """导入任务数量概览。"""
    return import_tasks.get_import_task_stats(db, resolve_data_scope(db, actor))


@router.get("", response_model=Page[LibraryImportTaskOut], summary="导入任务历史")
def list_import_tasks(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
    view: LibraryImportTaskView = "all",
    keyword: Annotated[str | None, Query(max_length=200)] = None,
    project_id: Annotated[int | None, Query()] = None,
    batch_id: Annotated[str | None, Query(max_length=40)] = None,
    sort: Annotated[
        str,
        Query(description="排序字段，仅支持 document_title / created_at，前缀 - 表示倒序"),
    ] = "-created_at",
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> Page[LibraryImportTaskOut]:
    """导入任务历史。"""
    rows, total = import_tasks.list_import_tasks(
        db,
        data_scope=resolve_data_scope(db, actor),
        view=view,
        keyword=keyword,
        project_id=project_id,
        batch_id=batch_id,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return Page(
        items=[LibraryImportTaskOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=LibraryImportTaskBatchCreateResult,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="批量创建资料导入任务",
)
def create_import_tasks(
    payload: LibraryImportTaskCreate,
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_IMPORT_ADD, *IMPORT_MENUS))],
) -> LibraryImportTaskBatchCreateResult:
    """批量创建资料导入任务。"""
    batch_id, tasks, jobs, errors = import_tasks.create_import_tasks(
        db,
        payload,
        actor,
        resolve_data_scope(db, actor),
    )
    if settings.library_inline_processing:
        for job in jobs:
            background_tasks.add_task(run_library_job, job.id, session_engine(db))
    return LibraryImportTaskBatchCreateResult(
        batch_id=batch_id,
        tasks=[LibraryImportTaskOut.model_validate(task) for task in tasks],
        errors=errors,
    )


@router.get("/{task_id}", response_model=LibraryImportTaskDetail, summary="导入任务详情与持久化草稿")
def get_import_task_detail(
    task_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
) -> LibraryImportTaskDetail:
    """导入任务详情与持久化草稿。"""
    task = import_tasks.get_import_task(db, task_id, resolve_data_scope(db, actor))
    return _build_import_task_detail(task)


@router.post(
    "/{task_id}/retry",
    response_model=LibraryImportTaskOut,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="重新解析导入任务",
)
def retry_import_task(
    task_id: int,
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_IMPORT_RETRY, *IMPORT_MENUS))],
) -> LibraryImportTaskOut:
    """重新解析导入任务。"""
    job = import_tasks.retry_import_task(db, task_id, actor, resolve_data_scope(db, actor))
    if settings.library_inline_processing:
        background_tasks.add_task(run_library_job, job.id, session_engine(db))
    task = import_tasks.get_import_task(db, task_id, resolve_data_scope(db, actor))
    return LibraryImportTaskOut.model_validate(task)


@router.post(
    "/{task_id}/commit",
    response_model=LibraryImportCommitResult,
    summary="确认草稿并生成记录",
)
def commit_import_task(
    task_id: int,
    payload: LibraryImportTaskCommitRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_IMPORT_COMMIT, *IMPORT_MENUS))],
) -> LibraryImportCommitResult:
    """确认草稿并生成记录。"""
    result = import_tasks.commit_import_task(
        db,
        task_id,
        payload,
        actor,
        resolve_data_scope(db, actor),
    )
    return LibraryImportCommitResult.model_validate(result)


def _build_import_task_detail(task: LibraryImportTask) -> LibraryImportTaskDetail:
    """把任务实体组装成带草稿明细的详情响应。"""
    data = LibraryImportTaskOut.model_validate(task).model_dump()
    return LibraryImportTaskDetail(
        **data,
        draft=task.draft,
        items=[LibraryImportItemOut.model_validate(item) for item in task.generated_items],
    )
