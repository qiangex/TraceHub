"""登录与当前用户。"""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession
from app.core.permissions import collect_menu_access, collect_permissions, get_role_keys
from app.core.security import create_access_token
from app.models import MenuType
from app.schemas.auth import CurrentUserOut, LoginRequest, MenuRouteMetaOut, TokenResponse
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=TokenResponse, summary="登录")
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = user_service.authenticate(db, payload.username, payload.password)
    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=_current_user_out(db, user))


@router.get("/me", response_model=CurrentUserOut, summary="当前登录用户")
def read_me(user: CurrentUser, db: DbSession) -> CurrentUserOut:
    return _current_user_out(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="退出登录")
def logout(user: CurrentUser) -> None:
    """JWT 无状态，退出由前端清除令牌；此接口保留用于审计与后续令牌吊销。"""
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
