"""开发环境内联处理资料任务；生产环境由独立 Worker 消费同一队列。"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from app.core import library_policy
from app.models import LibraryJob
from app.services.library import jobs as library_jobs

logger = logging.getLogger(__name__)


def run_library_job(job_id: int, bind: Engine | Connection) -> None:
    """在 API 进程内执行资料任务。"""
    with Session(bind=bind, autoflush=False, expire_on_commit=False) as db:
        job = db.get(LibraryJob, job_id)
        if job is None or job.status == "done":
            return
        now = datetime.now(UTC).replace(tzinfo=None)
        job.status = "running"
        job.locked_by = "api-inline"
        job.attempts += 1
        job.started_at = now
        job.lease_until = now + timedelta(seconds=library_policy.WORKER_LEASE_SECONDS)
        db.commit()
        logger.info("内联处理资料任务 job=%s kind=%s", job.id, job.kind)
        library_jobs.run_job(db, job)
