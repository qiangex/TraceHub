"""开发环境内联处理资料任务；生产环境由独立 Worker 消费同一队列。"""

import logging

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from app.services.library import jobs as library_jobs

logger = logging.getLogger(__name__)


def run_library_job(job_id: int, bind: Engine | Connection) -> None:
    """在 API 进程内执行资料任务。"""
    with Session(bind=bind, autoflush=False, expire_on_commit=False) as db:
        job = library_jobs.claim_inline_job(db, job_id)
        if job is None:
            return
        logger.info("内联处理资料任务 job=%s kind=%s", job.id, job.kind)
        library_jobs.run_job(db, job, retry=False)
