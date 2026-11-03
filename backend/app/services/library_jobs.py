"""资料处理任务队列：PostgreSQL 租约领取与失败恢复。"""

import logging
import threading
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import LibraryProcessingJob
from app.services import import_tasks, library_service

logger = logging.getLogger(__name__)


def claim_job(db: Session, worker_id: str) -> LibraryProcessingJob | None:
    now = datetime.now(UTC).replace(tzinfo=None)
    recovered = db.execute(
        update(LibraryProcessingJob)
        .where(
            LibraryProcessingJob.status == "running",
            LibraryProcessingJob.lease_until.is_not(None),
            LibraryProcessingJob.lease_until < now,
            LibraryProcessingJob.attempts < LibraryProcessingJob.max_attempts,
        )
        .values(status="queued", locked_by=None, lease_until=None, available_at=now)
    )
    db.commit()
    if recovered.rowcount:
        logger.warning("重新入队 %s 个租约过期的资料任务", recovered.rowcount)

    job = db.execute(
        select(LibraryProcessingJob)
        .where(
            LibraryProcessingJob.status == "queued",
            LibraryProcessingJob.available_at <= now,
            LibraryProcessingJob.attempts < LibraryProcessingJob.max_attempts,
        )
        .order_by(LibraryProcessingJob.available_at, LibraryProcessingJob.id)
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
    job.lease_until = now + timedelta(seconds=settings.library_worker_lease_seconds)
    db.commit()
    db.refresh(job)
    return job


def run_job(db: Session, job: LibraryProcessingJob) -> None:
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
            library_service.process_upload(db, job.draft_id)
        elif job.kind == "reprocess" and job.version_id is not None:
            library_service.process_version(db, job.version_id)
        elif job.kind == "import_parse":
            task_id = int((job.payload or {}).get("task_id") or 0)
            if task_id <= 0:
                raise ValueError("导入任务缺少 task_id")
            import_tasks.run_parse_task(db, task_id)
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
        failed = db.get(LibraryProcessingJob, job.id)
        if failed is not None:
            failed.last_error = str(exc)[:4000]
            failed.locked_by = None
            failed.lease_until = None
            if failed.attempts >= failed.max_attempts:
                failed.status = "failed"
                failed.finished_at = datetime.now(UTC).replace(tzinfo=None)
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

    finished = db.get(LibraryProcessingJob, job.id)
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
    interval = max(5, min(settings.library_worker_heartbeat_seconds, settings.library_worker_lease_seconds // 3))
    while not stop.wait(interval):
        try:
            with SessionLocal() as heartbeat_db:
                renewed = _renew_lease(heartbeat_db, job_id, worker_id)
            if not renewed:
                return
        except Exception:  # noqa: BLE001 - 心跳失败交给租约到期后的恢复逻辑
            continue


def _renew_lease(db: Session, job_id: int, worker_id: str) -> bool:
    if not worker_id:
        return False
    now = datetime.now(UTC).replace(tzinfo=None)
    result = db.execute(
        update(LibraryProcessingJob)
        .where(
            LibraryProcessingJob.id == job_id,
            LibraryProcessingJob.status == "running",
            LibraryProcessingJob.locked_by == worker_id,
        )
        .values(lease_until=now + timedelta(seconds=settings.library_worker_lease_seconds))
    )
    db.commit()
    return bool(result.rowcount)
