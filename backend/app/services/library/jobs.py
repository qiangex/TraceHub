"""资料处理任务队列：PostgreSQL 租约领取与失败恢复。"""

import logging
import threading
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core import library_policy
from app.db.session import session_engine
from app.models import LibraryDraft, LibraryImportTask, LibraryJob, LibraryVersion
from app.services.library import import_task as import_tasks
from app.services.library import upload as upload_service
from app.services.library import version as version_service

logger = logging.getLogger(__name__)


def claim_job(db: Session, worker_id: str) -> LibraryJob | None:
    """领取一个可执行的资料任务。"""
    now = datetime.now(UTC).replace(tzinfo=None)
    stale_jobs = list(
        db.execute(
            select(LibraryJob)
            .where(
                LibraryJob.status == "running",
                LibraryJob.lease_until.is_not(None),
                LibraryJob.lease_until < now,
            )
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        ).scalars()
    )
    for stale in stale_jobs:
        if stale.attempts >= stale.max_attempts:
            stale.status = "failed"
            stale.locked_by = None
            stale.lease_until = None
            stale.finished_at = now
            stale.last_error = "资料任务执行中断，已达到最大重试次数"
            _fail_job_target(db, stale)
            continue
        stale.status = "queued"
        stale.locked_by = None
        stale.lease_until = None
        stale.available_at = now
        if stale.kind == "import_parse":
            task_id = _import_task_id(stale)
            if task_id is not None:
                import_tasks.requeue_interrupted_parse(db, task_id)
    db.commit()
    if stale_jobs:
        logger.warning("已恢复或结束 %s 个租约过期的资料任务", len(stale_jobs))

    return _claim_queued(db, worker_id, now)


def claim_inline_job(db: Session, job_id: int) -> LibraryJob | None:
    """开发环境只领取当前请求刚入队的任务。"""
    return _claim_queued(db, "api-inline", datetime.now(UTC).replace(tzinfo=None), job_id=job_id)


def _claim_queued(db: Session, worker_id: str, now: datetime, *, job_id: int | None = None) -> LibraryJob | None:
    stmt = select(LibraryJob).where(
        LibraryJob.status == "queued",
        LibraryJob.available_at <= now,
        LibraryJob.attempts < LibraryJob.max_attempts,
    )
    if job_id is not None:
        stmt = stmt.where(LibraryJob.id == job_id)
    job = db.execute(
        stmt.order_by(LibraryJob.available_at, LibraryJob.id)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
        .limit(1)
    ).scalar_one_or_none()
    if job is None:
        db.commit()
        return None
    job.status = "running"
    job.attempts += 1
    job.locked_by = worker_id
    job.started_at = now
    job.lease_until = now + timedelta(seconds=library_policy.WORKER_LEASE_SECONDS)
    db.commit()
    db.refresh(job)
    return job


def _import_task_id(job: LibraryJob) -> int | None:
    """导入队列载荷中的任务 ID 必须是正整数。"""
    task_id = job.payload.get("task_id") if isinstance(job.payload, dict) else None
    return task_id if type(task_id) is int and task_id > 0 else None


def _fail_job_target(db: Session, job: LibraryJob) -> None:
    """耗尽重试的租约同时结束仍在处理中的业务对象，恢复用户重试入口。"""
    if job.kind == "ingest" and job.draft_id is not None:
        draft = db.get(LibraryDraft, job.draft_id)
        if draft is not None and draft.status == "processing":
            draft.status = "failed"
            draft.error = job.last_error
    elif job.kind == "reprocess" and job.version_id is not None:
        version = db.get(LibraryVersion, job.version_id)
        if version is not None and version.status == "processing":
            version.status = "failed"
            version.index_status = "failed"
    elif job.kind == "import_parse":
        task_id = _import_task_id(job)
        task = db.get(LibraryImportTask, task_id) if task_id else None
        if task is not None and task.status in {"queued", "parsing"}:
            task.status = "failed"
            task.error = job.last_error
            task.finished_at = job.finished_at


class LeaseLost(RuntimeError):
    """当前尝试已经失去任务租约。"""


def _lock_claim(db: Session, job_id: int, worker_id: str, attempt: int) -> LibraryJob | None:
    row = db.execute(
        select(LibraryJob)
        .where(
            LibraryJob.id == job_id,
            LibraryJob.status == "running",
            LibraryJob.locked_by == worker_id,
            LibraryJob.attempts == attempt,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if row is None or row.lease_until is None or row.lease_until <= datetime.now(UTC).replace(tzinfo=None):
        return None
    return row


def run_job(db: Session, job: LibraryJob, *, retry: bool = True) -> None:
    """运行一次尝试，只有当前领取者能发布结果或安排重试。"""
    started = time.monotonic()
    job_id, worker_id, attempt = job.id, job.locked_by or "", job.attempts
    kind, draft_id, version_id = job.kind, job.draft_id, job.version_id
    task_id = _import_task_id(job) if kind == "import_parse" else None

    def guard() -> None:
        if _lock_claim(db, job_id, worker_id, attempt) is None:
            raise LeaseLost()

    def publish() -> None:
        current = _lock_claim(db, job_id, worker_id, attempt)
        if current is None:
            raise LeaseLost()
        current.status = "done"
        current.finished_at = datetime.now(UTC).replace(tzinfo=None)
        current.locked_by = None
        current.lease_until = None
        current.last_error = None

    stop = threading.Event()
    heartbeat = threading.Thread(
        target=_heartbeat_loop,
        args=(session_engine(db), job_id, worker_id, attempt, stop),
        name=f"library-job-{job_id}-heartbeat",
        daemon=True,
    )
    heartbeat.start()
    try:
        if kind == "ingest" and draft_id is not None:
            upload_service.process_upload(db, draft_id, publish=publish)
        elif kind == "reprocess" and version_id is not None:
            version_service.process_version(db, version_id, publish=publish)
        elif kind == "import_parse" and task_id is not None:
            import_tasks.run_import_task_parse(db, task_id, guard=guard, publish=publish)
        else:
            raise ValueError("资料处理任务缺少目标")
        # 目标已经完成时处理器会跳过，这次领取仍需正常结单。
        current = db.get(LibraryJob, job_id)
        if current is None or current.status != "done" or current.attempts != attempt:
            publish()
            db.commit()
        logger.info("资料任务完成 job=%s kind=%s duration=%.1fs", job_id, kind, time.monotonic() - started)
    except LeaseLost:
        db.rollback()
        logger.warning("已丢弃失去租约的资料处理结果 job=%s attempt=%s", job_id, attempt)
    except Exception as exc:  # noqa: BLE001 - 任务失败要落库后继续处理下一条
        logger.exception("资料任务失败 job=%s kind=%s", job_id, kind)
        db.rollback()
        failed = _lock_claim(db, job_id, worker_id, attempt)
        if failed is None:
            db.rollback()
            return
        failed.last_error = str(getattr(exc, "detail", exc))[:2000]
        failed.locked_by = None
        failed.lease_until = None
        now = datetime.now(UTC).replace(tzinfo=None)
        if not retry or failed.attempts >= failed.max_attempts:
            failed.status = "failed"
            failed.finished_at = now
            _fail_job_target(db, failed)
        else:
            failed.status = "queued"
            failed.available_at = now + timedelta(seconds=min(60, 2**attempt))
            if task_id:
                import_tasks.requeue_interrupted_parse(db, task_id)
        db.commit()
    finally:
        stop.set()
        heartbeat.join(timeout=5)


def _heartbeat_loop(bind: Engine, job_id: int, worker_id: str, attempt: int, stop: threading.Event) -> None:
    """长 OCR/转换期间持续续租；独立会话避免和业务事务互相锁住。"""
    interval = max(
        5,
        min(library_policy.WORKER_HEARTBEAT_SECONDS, library_policy.WORKER_LEASE_SECONDS // 3),
    )
    while not stop.wait(interval):
        try:
            with Session(bind) as heartbeat_db:
                renewed = _renew_lease(heartbeat_db, job_id, worker_id, attempt)
            if not renewed:
                return
        except Exception:  # noqa: BLE001 - 心跳失败交给租约到期后的恢复逻辑
            continue


def _renew_lease(db: Session, job_id: int, worker_id: str, attempt: int) -> bool:
    """为当前 Worker 续租任务。"""
    if not worker_id:
        return False
    now = datetime.now(UTC).replace(tzinfo=None)
    result = db.execute(
        update(LibraryJob)
        .where(
            LibraryJob.id == job_id,
            LibraryJob.status == "running",
            LibraryJob.locked_by == worker_id,
            LibraryJob.attempts == attempt,
            LibraryJob.lease_until > now,
        )
        .values(lease_until=now + timedelta(seconds=library_policy.WORKER_LEASE_SECONDS))
    )
    db.commit()
    return bool(result.rowcount)
