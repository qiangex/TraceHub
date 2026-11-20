"""资料库导入任务：批量入队、后台解析、草稿持久化和确认入库。"""

import logging
import threading
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import false, func, or_, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, selectinload

from app.core import library_policy
from app.core.data_scope import DataScope, resolve_data_scope
from app.models import (
    LibraryImportItem,
    LibraryImportTask,
    LibraryJob,
    User,
)
from app.schemas.library.import_parse import LibraryImportParseResult
from app.schemas.library.import_task import (
    LibraryDocumentCommitRequest,
    LibraryImportTaskCommitRequest,
    LibraryImportTaskCreate,
    LibraryImportTaskStats,
)
from app.services.ledger import attachment as attachment_service
from app.services.ledger import project as project_service
from app.services.library import document as document_service
from app.services.library import document_import as document_import_service
from app.services.library import version as version_service
from app.services.library.parsing import assets

logger = logging.getLogger(__name__)

IMPORT_PARSE_MAX_ATTEMPTS = 2
RUNNING_STATUSES = ("queued", "parsing", "committing")
VIEW_STATUSES = {
    "active": RUNNING_STATUSES,
    "awaiting": ("awaiting_confirmation",),
    "completed": ("completed",),
    "failed": ("failed",),
}


def create_import_tasks(
    db: Session,
    payload: LibraryImportTaskCreate,
    actor: User,
    data_scope: DataScope,
) -> tuple[str, list[LibraryImportTask], list[LibraryJob], list[str]]:
    """为每份资料创建一个独立任务；单份校验失败不影响其他任务入队。"""
    if payload.project_id is not None:
        project_service.get_project(
            db,
            payload.project_id,
            data_scope=data_scope,
            require_active=True,
        )

    batch_id = uuid.uuid4().hex
    tasks: list[LibraryImportTask] = []
    jobs: list[LibraryJob] = []
    errors: list[str] = []

    for version_id in dict.fromkeys(payload.version_ids):
        try:
            version = version_service.get_version(db, version_id, data_scope)
            document = document_service.get_document(db, version.document_id, data_scope)
            if version.status != "ready":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"「{document.title}」V{version.version_no} 尚未处理完成",
                )
        except HTTPException as exc:
            errors.append(str(exc.detail))
            continue

        task = LibraryImportTask(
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
        job = LibraryJob(
            kind="import_parse",
            status="queued",
            payload={"task_id": task.id},
            # 第一次失败由任务记录解释原因；多留一次给 Worker 崩溃后的租约恢复。
            max_attempts=IMPORT_PARSE_MAX_ATTEMPTS,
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


def run_import_task_parse(db: Session, task_id: int) -> None:
    """由资料 Worker 调用；只有 queued 任务会真正执行。"""
    task = db.get(LibraryImportTask, task_id)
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

        document = document_service.get_document(db, task.document_id, None)
        parsed = document_import_service.parse_import(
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
        failed = db.get(LibraryImportTask, task_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = _error_text(exc)
            failed.finished_at = _now()
            db.commit()
        raise


def retry_import_task(
    db: Session,
    task_id: int,
    actor: User,
    data_scope: DataScope,
) -> LibraryJob:
    """重置导入任务并重新解析。"""
    task = get_import_task(db, task_id, data_scope)
    if task.status not in {"failed", "awaiting_confirmation"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="只有失败或待核对的任务可以重新解析",
        )
    if task.document_id is None or task.version_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源资料或版本已不存在")

    version_service.get_version(db, task.version_id, data_scope)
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
    job = LibraryJob(
        kind="import_parse",
        status="queued",
        payload={"task_id": task.id},
        max_attempts=IMPORT_PARSE_MAX_ATTEMPTS,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def commit_import_task(
    db: Session,
    task_id: int,
    payload: LibraryImportTaskCommitRequest,
    actor: User,
    data_scope: DataScope,
) -> dict:
    """确认导入任务并生成业务数据。"""
    task = get_import_task(db, task_id, data_scope)
    db.execute(
        select(LibraryImportTask.id)
        .where(LibraryImportTask.id == task.id)
        .with_for_update()
    ).scalar_one()
    db.refresh(task)
    if task.status != "awaiting_confirmation":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="任务当前不在待核对状态")
    if task.document_id is None or task.version_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源资料或版本已不存在")

    document = document_service.get_document(db, task.document_id, data_scope)
    version = version_service.get_version(db, task.version_id, data_scope)
    if version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="来源版本已不属于这份资料")

    draft = LibraryImportParseResult.model_validate(task.draft or {})
    task.status = "committing"
    task.started_at = _now()
    task.error = None
    db.commit()

    heartbeat = _start_commit_heartbeat(db, task.id)
    result: dict | None = None
    try:
        result = document_import_service.commit_import(
            db,
            document,
            LibraryDocumentCommitRequest(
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
            # 图片批次属于最初解析任务的发起人；协作者确认时仍按该归属校验，
            # 避免为了共享任务而放开所有临时图片。
            batch_owner_id=task.requested_by,
            commit=False,
        )

        now = _now()
        for item in result["items"]:
            db.add(
                LibraryImportItem(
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
    except Exception as exc:  # noqa: BLE001 - 失败原因必须展示在任务历史中
        logger.exception("导入任务生成记录失败 task=%s", task_id)
        db.rollback()
        if result is not None:
            for storage_key in result.get("_attachment_keys", []):
                attachment_service.delete_attachment_file(storage_key)
            if import_prefix := result.get("_import_prefix"):
                assets.discard_batch(import_prefix)
        failed = db.get(LibraryImportTask, task_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = _error_text(exc)
            failed.finished_at = _now()
            db.commit()
        raise
    finally:
        _stop_heartbeat(heartbeat)
    if import_prefix := result.get("_import_prefix"):
        assets.discard_batch(import_prefix)
    return result


def list_import_tasks(
    db: Session,
    *,
    data_scope: DataScope,
    view: str = "all",
    keyword: str | None = None,
    project_id: int | None = None,
    batch_id: str | None = None,
    sort: str = "-created_at",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[LibraryImportTask], int]:
    """分页查询导入任务。"""
    recover_stale_tasks(db)
    stmt = _apply_task_scope(select(LibraryImportTask), data_scope)
    statuses = VIEW_STATUSES.get(view)
    if statuses:
        stmt = stmt.where(LibraryImportTask.status.in_(statuses))
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                LibraryImportTask.document_title.ilike(pattern),
                LibraryImportTask.filename.ilike(pattern),
                LibraryImportTask.batch_id.ilike(pattern),
            )
        )
    if project_id is not None:
        stmt = stmt.where(LibraryImportTask.project_id == project_id)
    if batch_id:
        stmt = stmt.where(LibraryImportTask.batch_id == batch_id)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = list(
        db.execute(
            apply_sort(stmt.options(selectinload(LibraryImportTask.generated_items)), sort)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
    )
    return rows, total


def apply_sort(stmt, sort: str):
    """导入任务表只允许按资料名称或创建时间排序，未知字段回落到创建时间倒序。"""
    descending = sort.startswith("-")
    key = sort.lstrip("-+")
    column = {
        "document_title": LibraryImportTask.document_title,
        "created_at": LibraryImportTask.created_at,
    }.get(key, LibraryImportTask.created_at)
    order = column.desc() if descending else column.asc()
    return stmt.order_by(order, LibraryImportTask.id.desc())


def get_import_task(
    db: Session,
    task_id: int,
    data_scope: DataScope,
) -> LibraryImportTask:
    """按 ID 读取导入任务。"""
    recover_stale_tasks(db)
    task = db.execute(
        _apply_task_scope(
            select(LibraryImportTask)
            .where(LibraryImportTask.id == task_id)
            .options(selectinload(LibraryImportTask.generated_items)),
            data_scope,
        )
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="导入任务不存在")
    return task


def get_import_task_stats(db: Session, data_scope: DataScope) -> LibraryImportTaskStats:
    """统计导入任务数量。"""
    recover_stale_tasks(db)
    stmt = _apply_task_scope(
        select(LibraryImportTask.status, func.count(LibraryImportTask.id)).group_by(
            LibraryImportTask.status
        ),
        data_scope,
    )
    counts = dict(db.execute(stmt).all())
    return LibraryImportTaskStats(
        total=sum(counts.values()),
        running=sum(counts.get(item, 0) for item in RUNNING_STATUSES),
        awaiting=counts.get("awaiting_confirmation", 0),
        completed=counts.get("completed", 0),
        failed=counts.get("failed", 0),
    )


def recover_stale_tasks(db: Session) -> int:
    """把进程中断后仍停在运行态的任务转为失败，恢复重试入口。"""
    now = _now()
    cutoff = now - timedelta(seconds=library_policy.IMPORT_TASK_STALE_SECONDS)
    active_parse_ids = _active_parse_task_ids(db, now)
    stale_tasks = list(
        db.execute(
            select(LibraryImportTask)
            .where(
                LibraryImportTask.status.in_(("parsing", "committing")),
                LibraryImportTask.updated_at < cutoff,
            )
            .with_for_update(of=LibraryImportTask, skip_locked=True)
        ).scalars()
    )

    recovered = 0
    for task in stale_tasks:
        # 解析 Worker 还有有效租约时不能抢跑，可能只是大文件处理得比较久。
        if task.status == "parsing" and task.id in active_parse_ids:
            continue
        task.status = "failed"
        task.error = "任务处理超时，已自动停止，请重新解析"
        task.finished_at = now
        recovered += 1

    if recovered:
        db.commit()
        logger.warning("自动恢复 %s 个卡住的导入任务", recovered)
    return recovered


def requeue_interrupted_parse(db: Session, task_id: int) -> None:
    """Worker 租约过期后把同名解析任务放回排队态，供下一次领取继续执行。"""
    task = db.get(LibraryImportTask, task_id)
    if task is None or task.status != "parsing":
        return
    task.status = "queued"
    task.started_at = None
    task.finished_at = None
    task.error = None


def _active_parse_task_ids(db: Session, now: datetime) -> set[int]:
    """返回仍在解析中的任务编号。"""
    payloads = db.execute(
        select(LibraryJob.payload).where(
            LibraryJob.kind == "import_parse",
            LibraryJob.status == "running",
            LibraryJob.lease_until.is_not(None),
            LibraryJob.lease_until >= now,
        )
    ).scalars()
    task_ids: set[int] = set()
    for payload in payloads:
        task_id = (payload or {}).get("task_id")
        if task_id is not None:
            task_ids.add(int(task_id))
    return task_ids


def _start_commit_heartbeat(
    db: Session,
    task_id: int,
) -> tuple[threading.Event, threading.Thread] | None:
    """入库阶段没有 Worker 租约，用独立会话持续刷新活动时间。"""
    bind = db.get_bind()
    if not isinstance(bind, Engine):
        return None
    stop = threading.Event()
    thread = threading.Thread(
        target=_commit_heartbeat_loop,
        args=(bind, task_id, stop),
        name=f"import-task-{task_id}-heartbeat",
        daemon=True,
    )
    thread.start()
    return stop, thread


def _commit_heartbeat_loop(bind: Engine, task_id: int, stop: threading.Event) -> None:
    """确认入库期间定时续租任务。"""
    interval = max(
        5,
        min(library_policy.WORKER_HEARTBEAT_SECONDS, library_policy.IMPORT_TASK_STALE_SECONDS // 3),
    )
    while not stop.wait(interval):
        try:
            with Session(bind=bind, expire_on_commit=False) as heartbeat_db:
                result = heartbeat_db.execute(
                    update(LibraryImportTask)
                    .where(
                        LibraryImportTask.id == task_id,
                        LibraryImportTask.status == "committing",
                    )
                    .values(updated_at=_now())
                )
                heartbeat_db.commit()
            if not result.rowcount:
                return
        except Exception:  # noqa: BLE001 - 心跳失败不影响主事务，超时恢复会兜底
            continue


def _stop_heartbeat(heartbeat: tuple[threading.Event, threading.Thread] | None) -> None:
    """停止确认入库的心跳线程。"""
    if heartbeat is None:
        return
    stop, thread = heartbeat
    stop.set()
    thread.join(timeout=5)


def _apply_task_scope(stmt, data_scope: DataScope):
    """按数据范围过滤导入任务。"""
    if data_scope.unrestricted:
        return stmt

    conditions = []
    if data_scope.dept_ids:
        conditions.append(LibraryImportTask.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(LibraryImportTask.requested_by == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(or_(*conditions))


def _now() -> datetime:
    """返回不带时区的 UTC 当前时间。"""
    return datetime.now(UTC).replace(tzinfo=None)


def _error_text(exc: Exception) -> str:
    """截取可持久化的错误文本。"""
    if isinstance(exc, HTTPException):
        return str(exc.detail)[:4000]
    return str(exc).strip()[:4000] or exc.__class__.__name__
