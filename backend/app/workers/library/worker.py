"""资料库异步 Worker：消费转换、OCR、索引和版本归并任务。"""

import logging
import os
import signal
import socket
import time

from app.core import library_policy
from app.core.config import settings
from app.db.session import SessionLocal
from app.services.library import jobs as library_jobs

logger = logging.getLogger(__name__)
_stopping = False


def main() -> None:
    """命令行入口。"""
    logging.basicConfig(
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    signal.signal(signal.SIGTERM, _request_stop)
    signal.signal(signal.SIGINT, _request_stop)
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    logger.info("资料库 Worker 启动：%s", worker_id)

    while not _stopping:
        with SessionLocal() as db:
            job = library_jobs.claim_job(db, worker_id)
            if job is None:
                time.sleep(max(library_policy.WORKER_POLL_SECONDS, 0.2))
                continue
            logger.info("领取资料任务 job=%s kind=%s", job.id, job.kind)
            library_jobs.run_job(db, job)


def _request_stop(_signum: int, _frame: object) -> None:
    """处理停止信号并让 Worker 退出当前循环。"""
    global _stopping
    _stopping = True


if __name__ == "__main__":
    main()
