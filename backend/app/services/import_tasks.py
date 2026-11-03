"""资料库导入任务：批量入队、后台解析、草稿持久化和确认入库。"""

import logging
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import false, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, resolve_data_scope
from app.models import (
    DocumentImportTask,
    DocumentImportTaskItem,
    LibraryProcessingJob,
    User,
)
from app.schemas.document import DocumentParseResult
from app.schemas.import_task import (
    ImportTaskCommitRequest,
    ImportTaskCreate,
    ImportTaskStats,
)
from app.schemas.library import LibraryImportCommitRequest
from app.services import library_service, project_service

logger = logging.getLogger(__name__)

RUNNING_STATUSES = ("queued", "parsing", "committing")
VIEW_STATUSES = {
    "active": RUNNING_STATUSES,
    "awaiting": ("awaiting_confirmation",),
    "completed": ("completed",),
    "failed": ("failed",),
}


def create_tasks(
    db: Session,
    payload: ImportTaskCreate,
    actor: User,
    data_scope: DataScope,
) -> tuple[str, list[DocumentImportTask], list[LibraryProcessingJob], list[str]]:
    """为每份资料创建一个独立任务；单份校验失败不影响其他任务入队。"""
    if payload.project_id is not None:
        project_service.get_project(db, payload.project_id, data_scope=data_scope)

    batch_id = uuid.uuid4().hex
    tasks: list[DocumentImportTask] = []
    jobs: list[LibraryProcessingJob] = []
    errors: list[str] = []

    for version_id in dict.fromkeys(payload.version_ids):
        try:
            version = library_service.get_version(db, version_id, data_scope)
            document = library_service.get_document(db, version.document_id, data_scope)
            if version.status != "ready":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"「{document.title}」V{version.version_no} 尚未处理完成",
                )
        except HTTPException as exc:
            errors.append(str(exc.detail))
            continue

        task = DocumentImportTask(
            batch_id=batch_id,
            document_id=document.id,
            version_id=version.id,
            document_title=document.title,
            version_no=version.version_no,
            filename=version.original_filename,
            file_type=version.extension.lstrip("."),
            dept_id=document.dept_id,
            status="queued",
            mode=payload.mode,
            create_worklogs=payload.create_worklogs,
            project_id=payload.project_id,
            assignee_id=payload.assignee_id,
            requested_by=actor.id,
            warnings=[],
        )
        db.add(task)
        db.flush()
        job = LibraryProcessingJob(
            kind="import_parse",
            status="queued",
            payload={"task_id": task.id},
            max_attempts=1,
        )
        db.add(job)
        db.flush()
        tasks.append(task)
        jobs.append(job)

    if not tasks:
        db.rollback()
        detail = "；".join(errors) if errors else "没有可导入的资料版本"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)

    db.commit()
    for task in tasks:
        db.refresh(task)
    for job in jobs:
        db.refresh(job)
    return batch_id, tasks, jobs, errors


def run_parse_task(db: Session, task_id: int) -> None:
    """由资料 Worker 调用；只有 queued 任务会真正执行。"""
    task = db.get(DocumentImportTask, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="导入任务不存在")
    if task.status != "queued":
        return

    task.status = "parsing"
    task.started_at = _now()
    task.finished_at = None
    task.error = None
    db.commit()

    try:
        actor = db.get(User, task.requested_by) if task.requested_by else None
        if actor is None or not actor.is_active:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="发起人账号不可用")
        if task.document_id is None or task.version_id is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源资料或版本已不存在")

        document = library_service.get_document(db, task.document_id, None)
        parsed = library_service.parse_import(
            db,
            document,
            version_id=task.version_id,
            mode=task.mode,
            actor=actor,
            data_scope=resolve_data_scope(db, actor),
        )
        task.draft = parsed.model_dump(mode="json")
        task.parse_source = parsed.source
        task.entry_count = parsed.entry_count
        task.warnings = parsed.warnings
        task.status = "awaiting_confirmation"
        task.error = None
        db.commit()
    except Exception as exc:  # noqa: BLE001 - 失败必须落库，任务中心要能解释原因
        logger.exception("导入任务解析失败 task=%s", task_id)
        db.rollback()
        failed = db.get(DocumentImportTask, task_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = _error_text(exc)
            failed.finished_at = _now()
            db.commit()
        raise


def retry_task(
    db: Session,
    task_id: int,
    actor: User,
    data_scope: DataScope,
) -> LibraryProcessingJob:
    task = get_task(db, task_id, data_scope)
    if task.status not in {"failed", "awaiting_confirmation"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="只有失败或待核对的任务可以重新解析",
        )
    if task.document_id is None or task.version_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源资料或版本已不存在")

    library_service.get_version(db, task.version_id, data_scope)
    task.status = "queued"
    task.parse_source = None
    task.entry_count = 0
    task.created_count = 0
    task.worklog_count = 0
    task.attachment_count = 0
    task.warnings = []
    task.draft = None
    task.error = None
    task.started_at = None
    task.finished_at = None
    task.requested_by = actor.id
    job = LibraryProcessingJob(
        kind="import_parse",
        status="queued",
        payload={"task_id": task.id},
        max_attempts=1,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def commit_task(
    db: Session,
    task_id: int,
    payload: ImportTaskCommitRequest,
    actor: User,
    data_scope: DataScope,
) -> dict:
    task = get_task(db, task_id, data_scope)
    if task.status != "awaiting_confirmation":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="任务当前不在待核对状态")
    if task.document_id is None or task.version_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源资料或版本已不存在")

    document = library_service.get_document(db, task.document_id, data_scope)
    version = library_service.get_version(db, task.version_id, data_scope)
    if version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源版本已不属于这份资料")

    draft = DocumentParseResult.model_validate(task.draft or {})
    task.status = "committing"
    task.error = None
    db.commit()

    try:
        result = library_service.commit_import(
            db,
            document,
            LibraryImportCommitRequest(
                import_id=draft.import_id,
                project_id=payload.project_id if payload.project_id is not None else task.project_id,
                assignee_id=payload.assignee_id if payload.assignee_id is not None else task.assignee_id,
                create_worklogs=(
                    payload.create_worklogs
                    if payload.create_worklogs is not None
                    else task.create_worklogs
                ),
                entries=payload.entries,
                version_id=version.id,
                relation_type="source",
                locator={"imported_from": task.filename, "import_task_id": task.id},
            ),
            actor,
            data_scope,
            import_task_id=task.id,
        )

        now = _now()
        for item in result["items"]:
            db.add(
                DocumentImportTaskItem(
                    task_id=task.id,
                    item_id=item.id,
                    item_code=item.code,
                    item_title=item.title,
                    created_at=now,
                )
            )
        task.status = "completed"
        task.created_count = result["created"]
        task.worklog_count = result["worklogs"]
        task.attachment_count = result["attachments"]
        task.finished_at = now
        task.error = None
        db.commit()
        return result
    except Exception as exc:  # noqa: BLE001 - 失败原因必须展示在任务历史中
        logger.exception("导入任务生成记录失败 task=%s", task_id)
        db.rollback()
        failed = db.get(DocumentImportTask, task_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = _error_text(exc)
            failed.finished_at = _now()
            db.commit()
        raise


def list_tasks(
    db: Session,
    *,
    data_scope: DataScope,
    view: str = "all",
    keyword: str | None = None,
    project_id: int | None = None,
    batch_id: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[DocumentImportTask], int]:
    stmt = _apply_task_scope(select(DocumentImportTask), data_scope)
    statuses = VIEW_STATUSES.get(view)
    if statuses:
        stmt = stmt.where(DocumentImportTask.status.in_(statuses))
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                DocumentImportTask.document_title.ilike(pattern),
                DocumentImportTask.filename.ilike(pattern),
                DocumentImportTask.batch_id.ilike(pattern),
            )
        )
    if project_id is not None:
        stmt = stmt.where(DocumentImportTask.project_id == project_id)
    if batch_id:
        stmt = stmt.where(DocumentImportTask.batch_id == batch_id)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = list(
        db.execute(
            stmt.options(selectinload(DocumentImportTask.generated_items))
            .order_by(DocumentImportTask.created_at.desc(), DocumentImportTask.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
    )
    return rows, total


def get_task(
    db: Session,
    task_id: int,
    data_scope: DataScope,
) -> DocumentImportTask:
    task = db.execute(
        _apply_task_scope(
            select(DocumentImportTask)
            .where(DocumentImportTask.id == task_id)
            .options(selectinload(DocumentImportTask.generated_items)),
            data_scope,
        )
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="导入任务不存在")
    return task


def task_stats(db: Session, data_scope: DataScope) -> ImportTaskStats:
    stmt = _apply_task_scope(
        select(DocumentImportTask.status, func.count(DocumentImportTask.id)).group_by(
            DocumentImportTask.status
        ),
        data_scope,
    )
    counts = dict(db.execute(stmt).all())
    return ImportTaskStats(
        total=sum(counts.values()),
        running=sum(counts.get(item, 0) for item in RUNNING_STATUSES),
        awaiting=counts.get("awaiting_confirmation", 0),
        completed=counts.get("completed", 0),
        failed=counts.get("failed", 0),
    )


def _apply_task_scope(stmt, data_scope: DataScope):
    if data_scope.unrestricted:
        return stmt

    conditions = []
    if data_scope.dept_ids:
        conditions.append(DocumentImportTask.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(DocumentImportTask.requested_by == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(or_(*conditions))


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _error_text(exc: Exception) -> str:
    if isinstance(exc, HTTPException):
        return str(exc.detail)[:4000]
    return str(exc).strip()[:4000] or exc.__class__.__name__
