"""登录与当前用户。"""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession
from app.core.security import create_access_token
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserOut
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=TokenResponse, summary="登录")
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = user_service.authenticate(db, payload.username, payload.password)
    token = create_access_token(user.id, extra={"role": user.role})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut, summary="当前登录用户")
def read_me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="退出登录")
def logout(user: CurrentUser) -> None:
    """JWT 无状态，退出由前端清除令牌；此接口保留用于审计与后续令牌吊销。"""
    return None
