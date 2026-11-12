"""TraceHub 后端入口。"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.api.v1 import api_router
from app.core.config import settings
from app.core.deps import DbSession
from app.core.security import verify_password
from app.core.storage import get_storage
from app.db.session import SessionLocal
from app.models import User

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

DESCRIPTION = """
TraceHub —— 研发与运维追溯平台。

- **记录**：需求、整改问题、待跟进统一为一张表，用类型区分
- **检索**：关键词、项目、状态、负责人、标签、时间多维组合
- **跟进**：每条记录带完整的沟通时间线
- **AI**：自然语言录入、相似查重、跟进总结、周期报表（未配置模型时使用内置规则）
"""


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """应用启动与关闭时的生命周期钩子。"""
    get_storage()
    if settings.environment == "production":
        _ensure_default_admin_password_changed()
    yield


def _ensure_default_admin_password_changed() -> None:
    """生产环境拒绝仍使用内置默认密码的管理员账号。"""
    with SessionLocal() as db:
        admin = db.execute(select(User).where(User.username == "admin")).scalar_one_or_none()
        if admin is not None and verify_password("admin123", admin.hashed_password):
            raise RuntimeError("生产环境必须先在开发/测试环境修改内置管理员默认密码")


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description=DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.api_prefix}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/health", tags=["系统"], summary="健康检查")
def health(db: DbSession) -> dict:
    """健康检查。"""
    try:
        db.execute(text("select 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="数据库连接不可用",
        ) from exc
    return {"status": "ok", "app": settings.app_name, "version": __version__}
