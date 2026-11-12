"""数据库引擎与会话。"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# pool_pre_ping：连接被数据库重启或中间件掐断后，自动探活重连
engine = create_engine(settings.database_url, future=True, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)


def get_db() -> Iterator[Session]:
    """提供请求级数据库会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def session_engine(db: Session) -> Engine:
    """取出会话背后的 Engine，供后台任务创建独立连接。"""
    bind = db.get_bind()
    return bind.engine if isinstance(bind, Connection) else bind
