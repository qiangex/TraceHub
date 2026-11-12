"""认证相关。"""

from pydantic import BaseModel, Field

from app.schemas.system.user import UserOut


class MenuRouteMetaOut(BaseModel):
    """前端静态路由的菜单展示覆盖项。"""

    route_key: str
    menu_name: str
    order_num: int
    visible: str
    icon: str | None = None
    active_menu: str | None = None
    query_param: str | None = None
    is_cache: str


class CurrentUserOut(UserOut):
    """当前用户出参。"""
    role_keys: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    menu_route_keys: list[str] = Field(default_factory=list)
    menu_routes: list[MenuRouteMetaOut] = Field(default_factory=list)


class LoginRequest(BaseModel):
    """登录请求。"""
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """登录令牌。"""
    access_token: str
    token_type: str = "bearer"
    user: CurrentUserOut
