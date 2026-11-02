"""开发环境内联处理资料任务；生产环境由独立 Worker 消费同一队列。"""

import logging

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from app.models import LibraryProcessingJob
from app.services import library_jobs

logger = logging.getLogger(__name__)


def run_library_job(job_id: int, bind: Engine | Connection) -> None:
    with Session(bind=bind, autoflush=False, expire_on_commit=False) as db:
        job = db.get(LibraryProcessingJob, job_id)
        if job is None or job.status == "done":
            return
        job.status = "running"
        job.locked_by = "api-inline"
        db.commit()
        logger.info("内联处理资料任务 job=%s kind=%s", job.id, job.kind)
        library_jobs.run_job(db, job)
