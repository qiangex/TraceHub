"""FastAPI 依赖：当前用户、数据库会话、权限校验。"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.permissions import has_any_menu_access, has_permission
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    """从 Bearer Token 解析并加载当前用户。"""
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")

    payload = decode_access_token(credentials.credentials)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期，请重新登录")

    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不存在或已停用")
    if payload.get("ver") != user.token_version:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效，请重新登录")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_menu_permission(permission: str, *route_keys: str):
    """同时要求按钮权限与业务页面入口，避免跨页面调用写接口。"""

    def dependency(db: DbSession, user: CurrentUser) -> User:
        """校验按钮权限和菜单入口后返回当前用户。"""
        if not has_permission(db, user, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="没有访问该功能的权限")
        if route_keys and not has_any_menu_access(db, user, route_keys):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="没有访问该功能的菜单权限",
            )
        return user

    return dependency


def require_menu_access(*route_keys: str):
    """生成菜单访问依赖；不传路由时要求用户至少有一个可访问菜单。"""

    def dependency(db: DbSession, user: CurrentUser) -> User:
        """校验菜单访问权限后返回当前用户。"""
        if not has_any_menu_access(db, user, route_keys):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="没有访问该功能的菜单权限",
            )
        return user

    return dependency
