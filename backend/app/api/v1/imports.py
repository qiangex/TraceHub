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
from app.schemas.document import DocumentCommitResult, DocumentOptions
from app.schemas.import_task import (
    ImportTaskBatchCreateResult,
    ImportTaskCommitRequest,
    ImportTaskCreate,
    ImportTaskDetail,
    ImportTaskItemOut,
    ImportTaskOut,
    ImportTaskStats,
    ImportTaskView,
)
from app.services import import_tasks
from app.services.documents import get_document_options
from app.workers.library_inline import run_library_job

router = APIRouter(prefix="/imports", tags=["导入任务"])

IMPORT_MENUS = ("records_imports", "records_library", "records_ledger")
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("/options", response_model=DocumentOptions, summary="导入解析能力与限制")
def import_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
) -> DocumentOptions:
    return get_document_options(db)


@router.get("/stats", response_model=ImportTaskStats, summary="导入任务数量概览")
def import_stats(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
) -> ImportTaskStats:
    return import_tasks.task_stats(db, resolve_data_scope(db, actor))


@router.get("", response_model=Page[ImportTaskOut], summary="导入任务历史")
def list_import_tasks(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
    view: ImportTaskView = "all",
    keyword: Annotated[str | None, Query(max_length=200)] = None,
    project_id: Annotated[int | None, Query()] = None,
    batch_id: Annotated[str | None, Query(max_length=40)] = None,
    sort: Annotated[
        str,
        Query(description="排序字段，仅支持 document_title / created_at，前缀 - 表示倒序"),
    ] = "-created_at",
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> Page[ImportTaskOut]:
    rows, total = import_tasks.list_tasks(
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
        items=[ImportTaskOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=ImportTaskBatchCreateResult,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="批量创建资料导入任务",
)
def create_import_tasks(
    payload: ImportTaskCreate,
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_IMPORT_ADD, *IMPORT_MENUS))],
) -> ImportTaskBatchCreateResult:
    batch_id, tasks, jobs, errors = import_tasks.create_tasks(
        db,
        payload,
        actor,
        resolve_data_scope(db, actor),
    )
    if settings.library_inline_processing:
        for job in jobs:
            background_tasks.add_task(run_library_job, job.id, session_engine(db))
    return ImportTaskBatchCreateResult(
        batch_id=batch_id,
        tasks=[ImportTaskOut.model_validate(task) for task in tasks],
        errors=errors,
    )


@router.get("/{task_id}", response_model=ImportTaskDetail, summary="导入任务详情与持久化草稿")
def get_import_task(
    task_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*IMPORT_MENUS))],
) -> ImportTaskDetail:
    task = import_tasks.get_task(db, task_id, resolve_data_scope(db, actor))
    return _task_detail(task)


@router.post(
    "/{task_id}/retry",
    response_model=ImportTaskOut,
    status_code=http_status.HTTP_202_ACCEPTED,
    summary="重新解析导入任务",
)
def retry_import_task(
    task_id: int,
    background_tasks: BackgroundTasks,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_IMPORT_RETRY, *IMPORT_MENUS))],
) -> ImportTaskOut:
    job = import_tasks.retry_task(db, task_id, actor, resolve_data_scope(db, actor))
    if settings.library_inline_processing:
        background_tasks.add_task(run_library_job, job.id, session_engine(db))
    task = import_tasks.get_task(db, task_id, resolve_data_scope(db, actor))
    return ImportTaskOut.model_validate(task)


@router.post(
    "/{task_id}/commit",
    response_model=DocumentCommitResult,
    summary="确认草稿并生成记录",
)
def commit_import_task(
    task_id: int,
    payload: ImportTaskCommitRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_IMPORT_COMMIT, *IMPORT_MENUS))],
) -> DocumentCommitResult:
    result = import_tasks.commit_task(
        db,
        task_id,
        payload,
        actor,
        resolve_data_scope(db, actor),
    )
    return DocumentCommitResult.model_validate(result)


def _task_detail(task: LibraryImportTask) -> ImportTaskDetail:
    data = ImportTaskOut.model_validate(task).model_dump()
    return ImportTaskDetail(
        **data,
        draft=task.draft,
        items=[ImportTaskItemOut.model_validate(item) for item in task.generated_items],
    )
