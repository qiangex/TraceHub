"""登录与当前用户。"""

from ipaddress import ip_address, ip_network

from fastapi import APIRouter, HTTPException, Request, status

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession
from app.core.login_guard import clear_login_failures, ensure_login_allowed, record_login_failure
from app.core.permissions import collect_menu_access, collect_permissions, get_role_keys
from app.core.security import create_access_token
from app.models import MenuType
from app.schemas.system.auth import CurrentUserOut, LoginRequest, MenuRouteMetaOut, TokenResponse
from app.services.system import user as user_service

router = APIRouter(prefix="/system/auth", tags=["认证"])


@router.post("/login", response_model=TokenResponse, summary="登录")
def login(payload: LoginRequest, db: DbSession, request: Request) -> TokenResponse:
    """登录。"""
    buckets = _login_buckets(request, payload.username)
    for key, limit in buckets:
        ensure_login_allowed(key, limit)
    try:
        user = user_service.authenticate(db, payload.username, payload.password)
    except HTTPException:
        for key, _ in buckets:
            record_login_failure(key)
        raise
    # 成功登录只清账号维度；IP 总量继续按窗口保留，避免用正常账号重置攻击计数。
    clear_login_failures(buckets[1][0])
    token = create_access_token(user.id, user.token_version)
    return TokenResponse(access_token=token, user=_current_user_out(db, user))


@router.get("/me", response_model=CurrentUserOut, summary="当前登录用户")
def get_current_user(user: CurrentUser, db: DbSession) -> CurrentUserOut:
    """当前登录用户。"""
    return _current_user_out(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="退出登录")
def logout(user: CurrentUser, db: DbSession) -> None:
    """递增用户令牌版本，使当前账号已签发的全部令牌立即失效。"""
    user.token_version += 1
    db.commit()
    return None


def _current_user_out(db: DbSession, user: CurrentUser) -> CurrentUserOut:
    """附加角色标识与权限码，供前端菜单和按钮鉴权使用。"""
    menu_access = collect_menu_access(db, user)
    return CurrentUserOut.model_validate(user).model_copy(
        update={
            "role_keys": get_role_keys(user),
            "permissions": collect_permissions(db, user),
            "menu_route_keys": sorted(
                {menu.route_key for menu in menu_access if menu.menu_type == MenuType.MENU}
            ),
            "menu_routes": [
                MenuRouteMetaOut(
                    route_key=menu.route_key,
                    menu_name=menu.menu_name,
                    order_num=menu.order_num,
                    visible=menu.visible,
                    icon=menu.icon,
                    active_menu=menu.active_menu,
                    query_param=menu.query_param,
                    is_cache=menu.is_cache,
                )
                for menu in menu_access
            ],
        }
    )


def _login_buckets(request: Request, username: str) -> list[tuple[str, int]]:
    """返回登录限流使用的账号与 IP 键。"""
    host = _client_ip(request)
    account = username.strip().lower()
    return [
        (f"ip:{host}", settings.login_ip_max_attempts),
        (f"account:{account}", settings.login_max_attempts),
    ]


def _client_ip(request: Request) -> str:
    """只有直连对端在可信代理列表内时才采纳 X-Forwarded-For。"""
    peer = request.client.host if request.client else "unknown"
    if not _is_trusted_proxy(peer):
        return peer
    forwarded = request.headers.get("x-forwarded-for", "")
    # 右侧是离服务最近的代理；从右往左跳过可信代理，第一个不可信地址才是客户端。
    for candidate in reversed([item.strip() for item in forwarded.split(",") if item.strip()]):
        try:
            address = ip_address(candidate)
        except ValueError:
            continue
        if not _is_trusted_proxy(str(address)):
            return str(address)
    return peer


def _is_trusted_proxy(host: str) -> bool:
    """判断请求对端是否属于可信代理网段。"""
    try:
        peer = ip_address(host)
    except ValueError:
        return False
    return any(
        peer in ip_network(item, strict=False)
        for item in settings.trusted_proxy_ips
    )
