"""FastAPI 依赖：当前用户、数据库会话、权限校验。"""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import has_any_menu_access, has_permission
from app.core.security import decode_access_token, decode_calendar_feed_token
from app.db.session import get_db
from app.models import User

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


def require_permission(permission: str):
    """生成统一按钮权限依赖，只按角色的菜单授权判断。"""

    def dependency(db: DbSession, user: CurrentUser) -> User:
        if not has_permission(db, user, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该功能的权限")
        return user

    return dependency


def require_menu_access(*route_keys: str):
    """生成菜单访问依赖；不传路由时要求用户至少有一个可访问菜单。"""

    def dependency(db: DbSession, user: CurrentUser) -> User:
        if not has_any_menu_access(db, user, route_keys):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="没有访问该功能的菜单权限",
            )
        return user

    return dependency


def verify_ingest_token(
    x_tracehub_token: Annotated[str | None, Header(alias="X-TraceHub-Token")] = None,
) -> None:
    """外部系统（IM 机器人等）写入时校验的共享令牌。"""
    if not x_tracehub_token or x_tracehub_token != settings.ingest_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="写入令牌无效")


def verify_calendar_token(
    db: DbSession,
    token: Annotated[str | None, Query(description="日历订阅令牌，取自 CALENDAR_TOKEN 配置")] = None,
) -> User:
    """校验日历订阅令牌并返回令牌所属用户。

    日历客户端不会带 Authorization 头，令牌只能放进 URL，所以这里单独用一个只读令牌，
    不复用登录 JWT。令牌只包含用户 ID，查询时仍按该用户当前角色的数据范围过滤。
    """
    if not settings.calendar_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="未配置 CALENDAR_TOKEN，日历订阅未开启",
        )
    user_id = decode_calendar_feed_token(token or "")
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="订阅令牌无效")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="订阅账号不存在或已停用")
    return user
