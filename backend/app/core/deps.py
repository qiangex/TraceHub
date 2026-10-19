"""FastAPI 依赖：当前用户、数据库会话、权限校验。"""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import get_role_keys, has_permission
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")

    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期，请重新登录")

    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不存在或已停用")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def can_write(user: CurrentUser) -> User:
    """只读角色不能写入。"""
    if str(UserRole.VIEWER) in get_role_keys(user) and not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="当前账号为只读角色")
    return user


WriterUser = Annotated[User, Depends(can_write)]


def require_permission(permission: str):
    """生成统一权限依赖，管理员自动放行。"""

    def dependency(db: DbSession, user: CurrentUser) -> User:
        if not has_permission(db, user, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该功能的权限")
        return user

    return dependency


def verify_ingest_token(
    x_tracehub_token: Annotated[str | None, Header(alias="X-TraceHub-Token")] = None,
) -> None:
    """外部系统（IM 机器人等）写入时校验的共享令牌。"""
    if not x_tracehub_token or x_tracehub_token != settings.ingest_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="写入令牌无效")


def verify_calendar_token(
    token: Annotated[str | None, Query(description="日历订阅令牌，取自 CALENDAR_TOKEN 配置")] = None,
) -> None:
    """日历订阅入口的只读令牌。

    日历客户端不会带 Authorization 头，令牌只能放进 URL，所以这里单独用一个只读令牌，
    不复用写入用的 INGEST_TOKEN。没有配置 CALENDAR_TOKEN 时入口直接关闭，不出现"默认公开"的日历。
    """
    if not settings.calendar_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="未配置 CALENDAR_TOKEN，日历订阅未开启",
        )
    if token != settings.calendar_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="订阅令牌无效")
