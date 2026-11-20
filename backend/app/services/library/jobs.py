"""资料处理任务队列：PostgreSQL 租约领取与失败恢复。"""

import logging
import threading
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import library_policy
from app.db.session import SessionLocal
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
            task_id = int((stale.payload or {}).get("task_id") or 0)
            if task_id > 0:
                import_tasks.requeue_interrupted_parse(db, task_id)
    db.commit()
    if stale_jobs:
        logger.warning("已恢复或结束 %s 个租约过期的资料任务", len(stale_jobs))

    job = db.execute(
        select(LibraryJob)
        .where(
            LibraryJob.status == "queued",
            LibraryJob.available_at <= now,
            LibraryJob.attempts < LibraryJob.max_attempts,
        )
        .order_by(LibraryJob.available_at, LibraryJob.id)
        .with_for_update(skip_locked=True)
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
        task_id = int((job.payload or {}).get("task_id") or 0)
        task = db.get(LibraryImportTask, task_id) if task_id else None
        if task is not None and task.status in {"queued", "parsing"}:
            task.status = "failed"
            task.error = job.last_error
            task.finished_at = job.finished_at


def run_job(db: Session, job: LibraryJob) -> None:
    """执行资料任务并更新队列状态。"""
    started = time.monotonic()
    stop_heartbeat = threading.Event()
    heartbeat = threading.Thread(
        target=_heartbeat_loop,
        args=(job.id, job.locked_by or "", stop_heartbeat),
        name=f"library-job-{job.id}-heartbeat",
        daemon=True,
    )
    heartbeat.start()
    try:
        if job.kind == "ingest" and job.draft_id is not None:
            upload_service.process_upload(db, job.draft_id)
        elif job.kind == "reprocess" and job.version_id is not None:
            version_service.process_version(db, job.version_id)
        elif job.kind == "import_parse":
            task_id = int((job.payload or {}).get("task_id") or 0)
            if task_id <= 0:
                raise ValueError("导入任务缺少 task_id")
            import_tasks.run_import_task_parse(db, task_id)
        else:
            raise ValueError("资料处理任务缺少目标")
    except Exception as exc:  # noqa: BLE001 - 任务失败要落库后继续处理下一条
        logger.exception(
            "资料任务失败 job=%s kind=%s duration=%.1fs",
            job.id,
            job.kind,
            time.monotonic() - started,
        )
        db.rollback()
        failed = db.get(LibraryJob, job.id)
        if failed is not None:
            failed.last_error = str(exc)[:4000]
            failed.locked_by = None
            failed.lease_until = None
            if failed.attempts >= failed.max_attempts:
                failed.status = "failed"
                failed.finished_at = datetime.now(UTC).replace(tzinfo=None)
                _fail_job_target(db, failed)
            else:
                failed.status = "queued"
                failed.available_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(
                    seconds=min(60, 2**failed.attempts)
                )
            db.commit()
        return

    finally:
        stop_heartbeat.set()
        heartbeat.join(timeout=5)

    finished = db.get(LibraryJob, job.id)
    if finished is not None:
        finished.status = "done"
        finished.finished_at = datetime.now(UTC).replace(tzinfo=None)
        finished.locked_by = None
        finished.lease_until = None
        finished.last_error = None
        db.commit()
    logger.info(
        "资料任务完成 job=%s kind=%s duration=%.1fs",
        job.id,
        job.kind,
        time.monotonic() - started,
    )


def _heartbeat_loop(job_id: int, worker_id: str, stop: threading.Event) -> None:
    """长 OCR/转换期间持续续租；独立会话避免和业务事务互相锁住。"""
    interval = max(
        5,
        min(library_policy.WORKER_HEARTBEAT_SECONDS, library_policy.WORKER_LEASE_SECONDS // 3),
    )
    while not stop.wait(interval):
        try:
            with SessionLocal() as heartbeat_db:
                renewed = _renew_lease(heartbeat_db, job_id, worker_id)
            if not renewed:
                return
        except Exception:  # noqa: BLE001 - 心跳失败交给租约到期后的恢复逻辑
            continue


def _renew_lease(db: Session, job_id: int, worker_id: str) -> bool:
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
        )
        .values(lease_until=now + timedelta(seconds=library_policy.WORKER_LEASE_SECONDS))
    )
    db.commit()
    return bool(result.rowcount)
