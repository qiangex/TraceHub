"""SVN 仓库异步拉取任务。"""

import logging

from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models import CodeRepository, User
from app.services import code_repository_service

logger = logging.getLogger(__name__)


def run_repository_sync(
    repository_id: int,
    actor_id: int,
    bind: Engine | Connection,
) -> None:
    """在独立数据库会话中执行拉取，避免请求会话关闭影响后台任务。"""
    logger.info("开始 SVN 同步任务：repository_id=%s actor_id=%s", repository_id, actor_id)
    with Session(bind=bind, autoflush=False, expire_on_commit=False) as db:
        repository = db.get(CodeRepository, repository_id)
        actor = db.get(User, actor_id)
        if repository is None:
            return
        if actor is None:
            repository.sync_status = "failed"
            repository.sync_finished_at = utcnow()
            repository.sync_message = "发起拉取的用户不存在"
            repository.last_error = repository.sync_message
            db.commit()
            return
        code_repository_service.execute_repository_sync(db, repository, actor)
